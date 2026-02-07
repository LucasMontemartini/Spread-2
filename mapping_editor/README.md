# Editor de Mapeo - PROYECTOS ELECTROMECÁNICOS

Interfaz ligera para revisar y editar `candidate_mapping_PROYECTOS_ELECTROMECANICOS.json`.

Instrucciones rápidas:

1. Instalar dependencias (ya instaladas en el entorno): `fastapi`, `uvicorn`
2. Ejecutar el servidor local:

   ```bash
   uvicorn mapping_editor.app:app --reload --host 127.0.0.1 --port 8000
   ```

3. Abrir en el navegador: `http://127.0.0.1:8000`

4. Editar, marcar aprobados y presionar "Guardar". El archivo en el workspace `candidate_mapping_PROYECTOS_ELECTROMECANICOS.json` se sobrescribirá con la versión editada.

Notas:
- La interfaz es mínima y sirve para verificar/ajustar el mapeo. Podemos extenderla con búsqueda, filtros, y herramientas para marcar grupos y validaciones.
