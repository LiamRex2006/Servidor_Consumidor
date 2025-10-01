import uvicorn
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel
import requests
import sys
import os
import time
from typing import Dict, Any, List

# --- Importar el nuevo gestor de archivos ---
try:
    import file_manager
except ImportError:
    print("ERROR: No se pudo importar file_manager.py.")
    sys.exit(1)

# --- CONFIGURACIÓN DE CONEXIÓN CLAVE ---
# URL pública del productor en Render. 
PRODUCER_URL = os.environ.get("PRODUCER_URL", "https://servidor-productor.onrender.com") 
# Aumentamos el timeout para esperar la respuesta completa del Productor (que a su vez espera la IA Local)
TIMEOUT_SECONDS = 160 

app = FastAPI(title="Servidor de Peticiones (Consumidor) - Puerto 8000")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

class GameConfig(BaseModel):
    nombre_usuario: str
    foto_perfil: str
    tema: str # ej: javascript
    dificultad: str # ej: dificil
    curso: str # ej: asincronia-promises-asyncawait

# --- FUNCIÓN DE VERIFICACIÓN DE SALUD ---
def check_producer_health():
    """Verifica si el Servidor Productor está en línea antes de iniciar."""
    print(f"⚙️ Verificando conexión con el Productor en: {PRODUCER_URL}...")
    try:
        response = requests.get(PRODUCER_URL, timeout=5)
        response.raise_for_status()
        print("✅ Productor en línea. Verificación OK.")
        return True
    except requests.exceptions.RequestException as e:
        print(f"❌ ERROR CRÍTICO: El servidor Productor ({PRODUCER_URL}) NO está en línea o es inaccesible.")
        print(f"Detalle: {e}")
        # Punto crítico: Detiene la ejecución del proceso de arranque.
        sys.exit(1)
        return False # No se alcanza, pero se mantiene por firma.

# 📌 NUEVO EVENTO DE INICIO CRÍTICO
@app.on_event("startup")
def startup_event():
    """Ejecuta la verificación de salud del Productor y asegura la existencia del directorio de cursos."""
    print("--- ⚙️ Ejecutando eventos de inicialización de FastAPI ---")
    
    # 1. Ejecutar la verificación crítica del Productor
    check_producer_health() 
    
    # 2. Asegurar que el directorio 'cursos' exista
    file_manager.CURSOS_DIR.mkdir(parents=True, exist_ok=True)
    
    print("✅ Inicialización de Consumidor completada. El servidor está listo para las peticiones.")

# --- ENDPOINT PRINCIPAL: INICIO DE JUEGO ---

@app.post("/start-game", response_model=Dict[str, Any])
def start_game(config: GameConfig):
    """
    1. Carga curso.json.
    2. Carga preguntas.json, lo elimina del disco y lo cachea.
    3. Envia solicitud SÍNCRONA al Productor para regenerar el pool.
    4. Guarda las nuevas preguntas regeneradas.
    5. Devuelve la lista de preguntas antiguas al Frontend.
    """
    # 📌 Esta ruta es la clave que debe enviarse al Productor
    path_curso = f"{config.tema}/{config.dificultad}/{config.curso}"
    print(f"\n--- ⚡ Petición de inicio de juego para: {path_curso} ---")
    
    # 1. Cargar curso.json
    try:
        curso_data = file_manager.load_course_json(config.tema, config.dificultad, config.curso)
    except FileNotFoundError as e:
        print(f"❌ {e}")
        raise HTTPException(status_code=404, detail=f"Curso no encontrado localmente: {path_curso}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error al cargar curso.json: {e}")

    # 2. Cargar preguntas.json, cachear y eliminar del disco
    try:
        preguntas_enviadas = file_manager.load_local_questions(config.tema, config.dificultad, config.curso)
        if not preguntas_enviadas:
            print("⚠️ Advertencia: No se encontraron preguntas previas. Enviando lista vacía al frontend.")
    except Exception as e:
        print(f"❌ Error durante la gestión local de preguntas: {e}")
        preguntas_enviadas = []
        
    # 3. Enviar solicitud SÍNCRONA al Productor
    try:
        print(f"🚀 Solicitando regeneración SÍNCRONA al Productor...")
        
        # El Productor ahora espera la clave 'path'
        producer_payload = {
            "path": path_curso  # Usamos la ruta relativa completa
        }
        
        response = requests.post(
            f"{PRODUCER_URL}/regenerate-questions", 
            json=producer_payload,
            timeout=TIMEOUT_SECONDS
        )
        response.raise_for_status() 
        
        regenerated_data = response.json()
        
        # El Productor devuelve la lista de preguntas bajo la clave 'questions'
        preguntas_regeneradas = regenerated_data.get("questions", [])

        # 4. Guardar las nuevas preguntas
        if preguntas_regeneradas:
            file_manager.save_regenerated_questions(
                config.tema, config.dificultad, config.curso, preguntas_regeneradas
            )
            print(f"✅ Recibidas y guardadas {len(preguntas_regeneradas)} nuevas preguntas.")
        else:
            print("⚠️ Advertencia: La respuesta del Productor no contenía preguntas.")

    except requests.exceptions.RequestException as e:
        print(f"❌ ERROR SÍNCRONO con el Productor/IA Local: {e}")
        # Si la generación falla, lanzamos un error 503 para el frontend
        raise HTTPException(
            status_code=503, 
            detail=f"Fallo crítico al obtener preguntas de la IA. La IA o el Productor no respondieron correctamente: {e}"
        )

    # 5. Devolver la respuesta al Frontend
    return JSONResponse(content={
        "status": "success",
        "usuario": config.nombre_usuario,
        "foto_perfil": config.foto_perfil,
        "tema": config.tema,
        "dificultad": config.dificultad,
        "curso": config.curso,
        "curso_data": curso_data,
        "preguntas": preguntas_enviadas # Devolvemos las preguntas ANTIGUAS/CACHEADAS
    })

@app.get("/")
def read_root():
    return {"message": "Servidor Consumidor activo"}

if __name__ == "__main__":
    # La lógica de check_producer_health() y mkdir() se ha movido al evento "startup" de FastAPI, 
    # que Uvicorn ejecuta automáticamente. Eliminamos las llamadas redundantes de aquí.
    print("\n🟢 Servidor Consumidor iniciado localmente. Escuchando en 0.0.0.0:8000\n")
    uvicorn.run(app, host="0.0.0.0", port=8000)