# file_manager.py
from pathlib import Path
import json
import os
from typing import Dict, Any, List

# --- CONFIGURACIÓN DE RUTAS ---
# Asume que la estructura de carpetas es: ServidorConsumidor/cursos/lenguaje/dificultad/tema/
# Ajusta esto si tu estructura es diferente.
BASE_DIR = Path(os.path.dirname(os.path.abspath(__file__)))
CURSOS_DIR = BASE_DIR / "cursos" 

# Caché simple en memoria para el último preguntas.json eliminado
LAST_QUESTIONS_CACHE: Dict[str, List[Dict[str, Any]]] = {}

def get_course_paths(tema: str, dificultad: str, curso: str) -> tuple[Path, Path, Path]:
    """Calcula las rutas absolutas y relativas."""
    ruta_relativa = f"{tema}/{dificultad}/{curso}"
    base_path = CURSOS_DIR / ruta_relativa
    curso_path = base_path / "curso.json"
    preguntas_path = base_path / "preguntas.json"
    return base_path, curso_path, preguntas_path, ruta_relativa

def load_local_questions(tema: str, dificultad: str, curso: str) -> List[Dict[str, Any]]:
    """Carga preguntas.json localmente y elimina el archivo, guardando una copia en caché."""
    _, _, preguntas_path, ruta_relativa = get_course_paths(tema, dificultad, curso)

    if not preguntas_path.exists():
        # Si el archivo no existe, intenta devolver la caché o una lista vacía
        return LAST_QUESTIONS_CACHE.get(ruta_relativa, [])

    # Leer el contenido del archivo
    with open(preguntas_path, "r", encoding="utf-8") as f:
        preguntas_data = json.load(f)

    # 1. Guardar copia en caché interna del servidor
    LAST_QUESTIONS_CACHE[ruta_relativa] = preguntas_data

    # 2. Eliminar el archivo local (para forzar la regeneración en el siguiente ciclo)
    os.remove(preguntas_path)
    print(f"✅ preguntas.json de '{ruta_relativa}' cargado en caché y eliminado.")
    
    return preguntas_data

def save_regenerated_questions(tema: str, dificultad: str, curso: str, preguntas: List[Dict[str, Any]]) -> Path:
    """Guarda las nuevas preguntas regeneradas por la IA en el directorio local."""
    base_path, _, preguntas_path, ruta_relativa = get_course_paths(tema, dificultad, curso)
    
    # Asegurarse de que el directorio exista
    base_path.mkdir(parents=True, exist_ok=True)
    
    with open(preguntas_path, "w", encoding="utf-8") as f:
        json.dump(preguntas, f, indent=4, ensure_ascii=False)
        
    print(f"💾 Nuevo preguntas.json guardado en: {preguntas_path}")
    return preguntas_path

def load_course_json(tema: str, dificultad: str, curso: str) -> Dict[str, Any]:
    """Carga el archivo curso.json."""
    _, curso_path, _, _ = get_course_paths(tema, dificultad, curso)
    if not curso_path.exists():
        raise FileNotFoundError(f"Archivo curso.json no encontrado en: {curso_path}")
        
    with open(curso_path, "r", encoding="utf-8") as f:
        return json.load(f)