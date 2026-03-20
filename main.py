import httpx
import psycopg2
from psycopg2 import IntegrityError
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel

app = FastAPI()

TMDB_API_KEY = "f04abfc0dd1fe017c036aa0b2dc7f41e" 
TMDB_BASE_URL = "https://api.themoviedb.org/3"
TMDB_IMAGE_BASE = "https://image.tmdb.org/t/p/w500"

DB_HOST = "localhost"
DB_NAME = "moviedex"      
DB_USER = "luis"      
DB_PASSWORD = "123456" 
DB_PORT = "5432"

def obtener_conexion():
    return psycopg2.connect(
        host=DB_HOST,
        dbname=DB_NAME,
        user=DB_USER,
        password=DB_PASSWORD,
        port=DB_PORT
    )

def inicializar_db():
    conexion = obtener_conexion()
    cursor = conexion.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS favoritos (
            id INTEGER PRIMARY KEY,
            titulo VARCHAR(255) NOT NULL
        )
    """)
    conexion.commit()
    cursor.close()
    conexion.close()

try:
    inicializar_db()
except Exception as e:
    print(f"Advertencia: No se pudo conectar a PostgreSQL. Detalles: {e}")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/")
def read_root():
    return FileResponse("index.html")

@app.get("/pelicula/{criterio}")
async def buscar_pelicula(criterio: str):
    if not TMDB_API_KEY or TMDB_API_KEY == "PON_TU_API_KEY_AQUI":
         raise HTTPException(status_code=500, detail="Falta configurar la API Key de TMDB")

    url = f"{TMDB_BASE_URL}/search/movie"
    params = {"api_key": TMDB_API_KEY, "query": criterio}
    
    async with httpx.AsyncClient() as client:
        try:
            response = await client.get(url, params=params)
        except httpx.RequestError:
            raise HTTPException(status_code=503, detail="TMDB no responde")
            
        if response.status_code != 200:
            raise HTTPException(status_code=502, detail="Error en la API de TMDB")
            
        data = response.json()
        resultados = data.get("results", [])
        
        if not resultados:
            raise HTTPException(status_code=404, detail="Película no encontrada")
            
        lista_peliculas = []
        for pelicula in resultados:
            poster_path = pelicula.get("poster_path")
            imagen_url = f"{TMDB_IMAGE_BASE}{poster_path}" if poster_path else None
            
            lista_peliculas.append({
                "id": pelicula.get("id"),
                "titulo": pelicula.get("title", ""),
                "calificacion": pelicula.get("vote_average"),
                "fecha_lanzamiento": pelicula.get("release_date", ""),
                "imagen": imagen_url
            })
            
        return lista_peliculas

class PeliculaFavorita(BaseModel):
    id: int
    titulo: str

@app.post("/favoritos")
def guardar_favorito(pelicula: PeliculaFavorita):
    conexion = obtener_conexion()
    cursor = conexion.cursor()
    
    try:
        cursor.execute(
            "INSERT INTO favoritos (id, titulo) VALUES (%s, %s)", 
            (pelicula.id, pelicula.titulo)
        )
        conexion.commit()
        return {"mensaje": "¡Película guardada en favoritos exitosamente!"}
    except IntegrityError:
        conexion.rollback()
        raise HTTPException(status_code=400, detail="La película ya está en favoritos")
    finally:
        cursor.close()
        conexion.close()

@app.get("/favoritos")
def ver_favoritos():
    conexion = obtener_conexion()
    cursor = conexion.cursor()
    
    try:
        cursor.execute("SELECT id, titulo FROM favoritos")
        registros = cursor.fetchall()
        lista_favoritos = [{"id": fila[0], "titulo": fila[1]} for fila in registros]
        return lista_favoritos
    except Exception as e:
        raise HTTPException(status_code=500, detail="Error al leer la base de datos")
    finally:
        cursor.close()
        conexion.close()