# -*- coding: utf-8 -*-
"""
Sistema de Turnos para Laboratorio Clínico
Implementación del Algoritmo de la Panadería de Lamport (Lamport's Bakery Algorithm)

Caso real: Varias ventanillas de recepción de un laboratorio clínico registran
pacientes de forma concurrente para una única estación de extracción de muestras.
El algoritmo garantiza que el orden de atención sea justo (FIFO) y que nunca dos
pacientes sean atendidos simultáneamente en el mismo box (exclusión mutua),
incluso si llegan solicitudes al mismo tiempo desde distintas ventanillas.
"""

from flask import Flask, render_template, request, redirect, url_for, send_file, flash
import threading
import time
import io
from datetime import datetime

from reportlab.lib.pagesizes import letter
from reportlab.lib import colors
from reportlab.lib.units import cm
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter

app = Flask(__name__)
app.secret_key = "lamport_lab_secret_key"

# --------------------------------------------------------------------------
# IMPLEMENTACIÓN DEL ALGORITMO DE LA PANADERÍA DE LAMPORT
# --------------------------------------------------------------------------
# n = número de ventanillas (procesos) que pueden solicitar turno
N_VENTANILLAS = 6

# Estructuras compartidas por todos los procesos (ventanillas)
choosing = [False] * N_VENTANILLAS   # ¿la ventanilla i está eligiendo número?
ticket = [0] * N_VENTANILLAS         # número de turno asignado a la ventanilla i

lock = threading.Lock()              # protege las estructuras internas de simulación
historial = []                       # historial de atenciones para reportes
contador_global = 0                  # contador de orden de llegada real (para mostrar)


def lamport_lock(i):
    """
    Sección de entrada del Algoritmo de la Panadería para el proceso i.
    Garantiza exclusión mutua y orden FIFO entre las N ventanillas.
    """
    choosing[i] = True
    # Toma el número más alto actual + 1 (como tomar un "número" en la panadería)
    ticket[i] = max(ticket) + 1
    choosing[i] = False

    for j in range(N_VENTANILLAS):
        if j == i:
            continue
        # Espera mientras j esté eligiendo su número
        while choosing[j]:
            time.sleep(0.001)
        # Espera si j tiene prioridad: menor ticket, o mismo ticket pero menor id
        while ticket[j] != 0 and (ticket[j], j) < (ticket[i], i):
            time.sleep(0.001)


def lamport_unlock(i):
    """Sección de salida: libera el turno de la ventanilla i."""
    ticket[i] = 0


def atender_paciente(idx_ventanilla, nombre_paciente, dni, tipo_examen, resultado_simulacion):
    """
    Simula el proceso de una ventanilla solicitando acceso exclusivo
    a la estación única de extracción de muestras.
    """
    global contador_global

    inicio_espera = datetime.now()
    lamport_lock(idx_ventanilla)  # SECCIÓN DE ENTRADA (Lamport)
    try:
        with lock:
            contador_global += 1
            orden_atencion = contador_global
            inicio_atencion = datetime.now()
            # Simula tiempo de uso exclusivo de la estación de extracción
            time.sleep(0.05)
            fin_atencion = datetime.now()

            registro = {
                "orden": orden_atencion,
                "ventanilla": idx_ventanilla + 1,
                "ticket_lamport": ticket[idx_ventanilla] if ticket[idx_ventanilla] != 0 else "-",
                "paciente": nombre_paciente,
                "dni": dni,
                "examen": tipo_examen,
                "hora_solicitud": inicio_espera.strftime("%H:%M:%S.%f")[:-3],
                "hora_atencion": inicio_atencion.strftime("%H:%M:%S.%f")[:-3],
                "duracion_ms": round((fin_atencion - inicio_atencion).total_seconds() * 1000, 2),
                "estado": resultado_simulacion,
            }
            resultado_simulacion["resultado"] = registro
    finally:
        lamport_unlock(idx_ventanilla)  # SECCIÓN DE SALIDA (Lamport)

    return registro


@app.route("/", methods=["GET"])
def index():
    return render_template("index.html", n_ventanillas=N_VENTANILLAS)


@app.route("/simular", methods=["POST"])
def simular():
    """
    Recibe N solicitudes simultáneas desde el formulario (pacientes en distintas
    ventanillas) y las lanza como hilos concurrentes para demostrar que el
    algoritmo de Lamport ordena el acceso a la estación de extracción sin
    condiciones de carrera, respetando el orden FIFO de solicitud.
    """
    global historial
    pacientes = []
    cantidad = int(request.form.get("cantidad", 0))

    for i in range(cantidad):
        nombre = request.form.get(f"nombre_{i}")
        dni = request.form.get(f"dni_{i}")
        examen = request.form.get(f"examen_{i}")
        if nombre and dni and examen:
            pacientes.append((nombre, dni, examen))

    resultados = [{} for _ in pacientes]
    hilos = []

    # Lanza todas las solicitudes "al mismo tiempo" para simular concurrencia real
    for idx, (nombre, dni, examen) in enumerate(pacientes):
        ventanilla = idx % N_VENTANILLAS
        t = threading.Thread(
            target=atender_paciente,
            args=(ventanilla, nombre, dni, examen, resultados[idx])
        )
        hilos.append(t)

    for t in hilos:
        t.start()
    for t in hilos:
        t.join()

    registros = [r["resultado"] for r in resultados if r]
    registros.sort(key=lambda r: r["orden"])

    historial = registros  # se guarda para exportación PDF/Excel

    return render_template("resultado.html", registros=registros)


@app.route("/exportar/pdf")
def exportar_pdf():
    """Genera un PDF con el historial de atención generado por el algoritmo."""
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=letter,
                             topMargin=1.5*cm, bottomMargin=1.5*cm)
    styles = getSampleStyleSheet()
    titulo_style = ParagraphStyle('titulo', parent=styles['Heading1'],
                                   alignment=TA_CENTER, fontSize=16)
    sub_style = ParagraphStyle('sub', parent=styles['Normal'],
                                alignment=TA_CENTER, fontSize=10, textColor=colors.grey)

    elementos = [
        Paragraph("Laboratorio Clínico Central", titulo_style),
        Paragraph("Reporte de Turnos - Algoritmo de la Panadería de Lamport", sub_style),
        Spacer(1, 0.5*cm),
    ]

    data = [["Orden", "Ventanilla", "Ticket", "Paciente", "DNI", "Examen",
             "Hora Solicitud", "Hora Atención", "Duración (ms)"]]
    for r in historial:
        data.append([
            r["orden"], r["ventanilla"], r["ticket_lamport"], r["paciente"],
            r["dni"], r["examen"], r["hora_solicitud"], r["hora_atencion"],
            r["duracion_ms"]
        ])

    tabla = Table(data, repeatRows=1)
    tabla.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1565C0')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('FONTSIZE', (0, 0), (-1, -1), 7.5),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#E3F2FD')]),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
    ]))
    elementos.append(tabla)
    elementos.append(Spacer(1, 0.5*cm))
    elementos.append(Paragraph(
        f"Generado el {datetime.now().strftime('%d/%m/%Y %H:%M:%S')}", sub_style))

    doc.build(elementos)
    buffer.seek(0)
    return send_file(buffer, as_attachment=True,
                      download_name="reporte_lamport_laboratorio.pdf",
                      mimetype="application/pdf")


@app.route("/exportar/excel")
def exportar_excel():
    """Genera un archivo Excel con el historial de atención generado por el algoritmo."""
    wb = Workbook()
    ws = wb.active
    ws.title = "Turnos Lamport"

    encabezados = ["Orden", "Ventanilla", "Ticket Lamport", "Paciente", "DNI",
                   "Examen", "Hora Solicitud", "Hora Atención", "Duración (ms)"]
    ws.append(encabezados)

    header_fill = PatternFill(start_color="1565C0", end_color="1565C0", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True)
    for col_num, _ in enumerate(encabezados, 1):
        cell = ws.cell(row=1, column=col_num)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center")

    for r in historial:
        ws.append([
            r["orden"], r["ventanilla"], r["ticket_lamport"], r["paciente"],
            r["dni"], r["examen"], r["hora_solicitud"], r["hora_atencion"],
            r["duracion_ms"]
        ])

    for col_num, _ in enumerate(encabezados, 1):
        ws.column_dimensions[get_column_letter(col_num)].width = 16

    buffer = io.BytesIO()
    wb.save(buffer)
    buffer.seek(0)
    return send_file(buffer, as_attachment=True,
                      download_name="reporte_lamport_laboratorio.xlsx",
                      mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")


if __name__ == "__main__":
    app.run(debug=True)
