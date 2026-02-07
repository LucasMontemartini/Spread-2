Contexto General del Proyecto (alineación)

Resumen
Este proyecto es una app interna técnica, usada por ingenieros y preventa. No es un SaaS ni un producto público.
Debe ser prolija, mantenible y escalable porque forma parte del sistema de calidad de la empresa.

Objetivo central
Formalizar relevamientos de campo informales (PDFs, notas, observaciones técnicas) en diagnósticos técnicos estructurados,
con trazabilidad por campo y potencial de certificación futura.

Rol del Excel (artefacto final)
Los archivos XLSX son el artefacto oficial del proceso. Funcionan como:
- Diagnóstico técnico formal
- Respaldo del sistema de calidad
- Base para anteproyectos y presupuestos

El formato del Excel es sagrado:
- No se cambian estructuras
- No se cambian estilos
- No se cambian ubicaciones de campos

El sistema solo sobrescribe celdas de datos, nunca el layout.
La UI debe reflejar el cuestionario y la exportación XLSX debe ser indistinguible de uno hecho a mano.

Objetivo de negocio / ingeniería
El objetivo principal es eficiencia técnica, no automatización ciega.
Queremos:
- Reducir drásticamente el tiempo de carga
- Eliminar la transcripción manual desde relevamientos informales
- Que el ingeniero revise, valide y corrija, pero no copie datos

La IA propone -> el ingeniero decide.

Criterios de éxito
- Tiempo ahorrado
- Nivel de completitud inicial del cuestionario
- Reducción de errores por transcripción
- Trazabilidad clara de qué fue deducido vs editado

Flujo real en producción (a soportar)
1. Relevamiento de campo crudo (PDF / texto / notas)
2. Carga al sistema
3. Autollenado propuesto por IA
4. Revisión y edición por ingeniero
5. Descarga del XLSX final (diagnóstico formal)

No hay usuarios finales externos en esta etapa.

Rol de la IA y arquitectura futura
El llenado automático se hará con IA vía API, orquestada con herramientas como n8n u otro sistema similar.

En esta etapa no hace falta implementar la integración con IA.
Sí es obligatorio:
- Preparar el sistema para consumir IA por API
- Definir bien los contratos de datos
- Estructurar los schemas como “output esperado” de la IA

Los JSON actuales no son el entregable final. Son el contrato intermedio entre:
- IA <-> sistema
- sistema <-> Excel

A futuro, la IA devolverá datos ya estructurados y esos datos se mapearán directamente a los XLSX.

Qué esperamos del repo en esta etapa
- Claridad conceptual (este documento + README)
- Schemas JSON alineados 1:1 con los cuestionarios reales
- Trazabilidad por campo (qué vino de IA, qué fue editado)
- UI de revisión fiel al Excel
- Pipeline claro: input informal -> revisión -> XLSX

No esperamos
- Lógica comercial
- Generación de layouts nuevos
- Redefinir cuestionarios
- Decisiones de ingeniería fuera del alcance del relevamiento
