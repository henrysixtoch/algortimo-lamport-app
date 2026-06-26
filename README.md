# Sistema de Turnos - Algoritmo de la Panadería de Lamport

Aplicación web en Flask que simula el sistema de turnos de un laboratorio clínico.

## Caso de uso
Varias ventanillas registran pacientes al mismo tiempo, pero hay una sola
estación de extracción de muestras. El algoritmo de Lamport asigna un
ticket a cada solicitud y garantiza exclusión mutua (nunca dos pacientes
son atendidos a la vez) y orden justo de atención (FIFO).

## Requisitos
```bash
pip install flask reportlab openpyxl
```

## Ejecutar
```bash
python app.py
```
Abrir en el navegador: http://127.0.0.1:5000

## Uso
1. Seleccionar cuántos pacientes solicitan turno.
2. Completar nombre, DNI y examen de cada uno.
3. Ejecutar la simulación.
4. Exportar el resultado a PDF o Excel.

## Estructura
```
lamport_app/
├── app.py              # Lógica del algoritmo y rutas Flask
└── templates/
    ├── index.html       # Formulario de registro
    └── resultado.html    # Tabla de resultados + exportación
```
