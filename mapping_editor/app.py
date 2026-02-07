from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
import os
import json

app = FastAPI()
BASE_DIR = os.path.dirname(__file__)
STATIC_DIR = os.path.join(BASE_DIR, "static")
# Mapping file is saved at workspace root
MAPPING_PATH = os.path.join(os.path.dirname(BASE_DIR), "candidate_mapping_PROYECTOS_ELECTROMECANICOS.json")

# mount static files
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

@app.get("/")
def index():
    return FileResponse(os.path.join(STATIC_DIR, "index.html"))

@app.get("/mapping")
def get_mapping():
    if os.path.exists(MAPPING_PATH):
        with open(MAPPING_PATH, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        return JSONResponse(content=data)
    return JSONResponse(content={"file": None, "mappings": []})

@app.post("/mapping")
async def save_mapping(request: Request):
    data = await request.json()
    if "mappings" not in data:
        return JSONResponse({"error": "invalid data"}, status_code=400)
    with open(MAPPING_PATH, "w", encoding="utf-8") as fh:
        json.dump(data, fh, ensure_ascii=False, indent=2)
    return JSONResponse({"saved": True})
