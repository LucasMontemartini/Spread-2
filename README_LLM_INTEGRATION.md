# Integración LLM para Autollenado Semántico

## Descripción

El sistema ahora soporta **extracción semántica usando LLM** para mejorar significativamente la calidad del autollenado de cuestionarios a partir de relevamientos de campo en PDF/texto.

### Componentes

- **`scripts/autofill_v2.py`**: Script principal mejorado (compatible con heurístico + LLM)
- **`llm_client.py`**: Abstracción de cliente LLM (soporta Ollama y OpenAI)
- **`agents/base_agent.py`**: Clase base para agentes de extracción
- **`agents/electromecanicos_agent.py`**: Agente especializado para proyectos electromecánicos con prompts optimizados

## Setup rápido

### Opción 1: Heurístico (sin LLM) - Ya está funcionando

```bash
python scripts/autofill_v2.py \
  --schema schema_PROYECTOS_ELECTROMECANICOS_DRAFT.json \
  --template "CUESTIONARIO PROYECTOS ELECTROMECÁNICOS (1).xlsx" \
  --input "Rlevaminto seccionador Palitos 3.pdf" \
  --output salida_llenada.xlsx
```

### Opción 2: Con Ollama local (RECOMENDADO para testing)

#### 1. Instalar Ollama

Descargar desde: https://ollama.ai

O en Linux:
```bash
curl https://ollama.ai/install.sh | sh
```

#### 2. Descargar modelo Mistral (ligero, rápido)

```bash
ollama pull mistral
```

O alternatives:
- `ollama pull llama2` (más pesado)
- `ollama pull neural-chat` (ligero, optimizado para chat)

#### 3. Iniciar servidor Ollama

```bash
ollama serve
# Queda escuchando en http://localhost:11434
```

#### 4. Ejecutar autollenado con LLM

En otra terminal:
```bash
python scripts/autofill_v2.py \
  --schema schema_PROYECTOS_ELECTROMECANICOS_DRAFT.json \
  --template "CUESTIONARIO PROYECTOS ELECTROMECÁNICOS (1).xlsx" \
  --input "Rlevaminto seccionador Palitos 3.pdf" \
  --output salida_llenada_con_llm.xlsx \
  --llm-backend ollama \
  --llm-model mistral
```

### Opción 3: Con OpenAI API

#### 1. Instalar cliente OpenAI

```bash
pip install openai
```

#### 2. Configurar API key

```bash
export OPENAI_API_KEY="sk-..."
```

#### 3. Ejecutar con OpenAI

```bash
python scripts/autofill_v2.py \
  --schema schema_PROYECTOS_ELECTROMECANICOS_DRAFT.json \
  --template "CUESTIONARIO PROYECTOS ELECTROMECÁNICOS (1).xlsx" \
  --input "Rlevaminto seccionador Palitos 3.pdf" \
  --output salida_llenada_con_llm.xlsx \
  --llm-backend openai \
  --llm-model gpt-3.5-turbo
```

## Entender los resultados

El archivo `trace_<timestamp>.json` contiene:

- **fields**: Cada campo extraído con:
  - `field_id`, `label`, `data_cell`
  - `proposed_value`: El valor propuesto (null si no se encontró)
  - `confidence`: "high", "medium", "low", "pending"
  - `reason`: Explicación de cómo se extrajo

- **tables**: Filas detectadas para tablas dinámicas

- **extraction_method**: "heuristic" o "ollama" / "openai"

### Ejemplo trace JSON

```json
{
  "fields": [
    {
      "field_id": "cliente",
      "label": "Cliente:",
      "data_cell": "B6",
      "proposed_value": "Empresa XYZ S.A.",
      "confidence": "high",
      "reason": "Mencionado explícitamente como cliente en sección inicial del documento"
    },
    {
      "field_id": "fecha",
      "data_cell": "B10",
      "proposed_value": "06/02/2026",
      "confidence": "high",
      "reason": "Fecha extraída del encabezado del documento"
    }
  ]
}
```

## Próximas mejoras planificadas

1. **Inserción dinámica de filas en tablas**: Mantener estilos y formato del template
2. **Agentes específicos**: Agregar agentes para IT-OT, Servicios Mantenimiento, Trabajos Spot
3. **Validación cruzada**: Comparar extraction heurística vs LLM para mayor confianza
4. **UI de revisión**: Editor web para validar/ajustar antes de exportar XLSX final
5. **Fine-tuning**: Entrenar/adaptar modelo local para maximizar precisión en dominio

## Troubleshooting

### Ollama no responde

```bash
# Verificar que el servidor está corriendo
curl http://localhost:11434/api/generate -d '{"model":"mistral"}'
# Debería devolver un JSON (aunque el modelo no haya respondido)
```

### Modelo no encontrado

```bash
ollama list
# Si falta mistral/llama2/etc:
ollama pull <model_name>
```

### Error en script Python

Instalar dependencias faltantes:
```bash
pip install pdfplumber python-docx requests openai
```

## Arquitectura

```
┌─────────────────────────────────────────┐
│  autofill_v2.py (script principal)      │
│  - Lee PDF/txt/docx                     │
│  - Elige: heurístico vs LLM             │
└──────────────┬──────────────────────────┘
               │
      ┌────────┴──────────┐
      │                   │
  ┌───▼────────────┐  ┌──▼────────────┐
  │  Heurístico    │  │  LLM Backend  │
  │  (regex, text) │  │  (Ollama/OAI) │
  └────────────────┘  └──┬───────────┘
                         │
                    ┌────▼─────────────┐
                    │  LLM Client      │
                    │  (abstracción)   │
                    └────┬─────────────┘
                         │
                 ┌───────┴──────────┐
                 │                  │
            ┌────▼─────────┐  ┌─────▼──────────┐
            │ Ollama svc   │  │ OpenAI API     │
            │ localhost:   │  │ (cloud)        │
            │ 11434        │  │                │
            └──────────────┘  └────────────────┘

    ┌────────────────────────────────────┐
    │  agents/                           │
    │  - base_agent.py (LLMAgent ABC)    │
    │  - electromecanicos_agent.py       │
    │    (prompts + parsing JSON)        │
    └────────────────────────────────────┘
```

## Uso en producción

1. Deployer Ollama en servidor interno (o usar API pública)
2. Crear agentes para cada tipo de proyecto (IT-OT, Mantenimiento, etc.)
3. Agregar UI web para revisión humana de extracciones antes de exportar
4. Implementar cache/histórico de extracciones para auditoría
5. Monitorear calidad con métricas de confianza por campo
