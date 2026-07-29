# PIXMAKER

![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB)
![License MIT](https://img.shields.io/badge/license-MIT-16A085)
![Tests](https://img.shields.io/badge/tests-16%20passing-0FBA81)
![Status](https://img.shields.io/badge/status-MVP-635BFF)

**Prepara imágenes para impresión, reduce desperdicio y genera PDFs listos para
producir.**

PIXMAKER es una aplicación de escritorio para pequeños negocios y usuarios no
técnicos. Valida la calidad real de cada imagen según su tamaño impreso,
distribuye piezas sobre la hoja y exporta un PDF sin modificar los originales.

![Interfaz principal de PIXMAKER](docs/ui-overview.png)

## Problema y solución

Preparar stickers, etiquetas, tarjetas o sublimaciones manualmente produce
errores de escala, archivos pixelados y consumo innecesario de papel. PIXMAKER
convierte ese trabajo en un flujo verificable:

```text
Elegir producto → cargar imágenes → validar DPI → calcular capacidad → exportar PDF
```

## Funciones principales

- Prediseños para stickers, etiquetas, taza de 11 oz, invitaciones, tarjetas de
  presentación, agradecimientos, cupones, fidelización, marcapáginas, etiquetas
  QR/precio, tags, entradas y gift cards.
- Hojas A5, A4, A3, Carta, Oficio y A4 horizontal.
- Medidas en milímetros o centímetros, con dimensiones personalizadas.
- Validación por DPI efectivo: rechazo bajo 120, advertencia entre 120 y 199,
  y aprobación desde 200 DPI.
- Carga acumulativa, arrastrar y soltar, miniaturas y eliminación individual.
- Cálculo de hojas, aprovechamiento y merma.
- Nombres de exportación únicos para conservar trabajos anteriores.
- PDF predeterminado y reporte técnico JSON opcional.
- Procesamiento completamente local y no destructivo.

## Resultados

| Imposición general A4 | Taza 11 oz: dos diseños por A4 |
|:---:|:---:|
| ![Piezas distribuidas en A4](docs/demo-output.png) | ![Dos diseños de taza en A4 horizontal](docs/mug-layout.png) |

El perfil envolvente para taza usa diseños de **240 × 90 mm**, margen exterior
de **10 mm** y separación de **10 mm**, logrando dos piezas por A4 horizontal.

## Instalación

Requiere Python 3.11 o superior.

```powershell
git clone https://github.com/ivanxopz/pixmaker.git
cd pixmaker
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python app.py --gui
```

En Windows también puede instalarse y ejecutarse con:

```powershell
.\run.ps1 -Install
```

## Uso por terminal

```powershell
python app.py foto1.jpg foto2.png --output exports
```

Perfil para taza de 11 oz:

```powershell
python app.py diseno1.jpg diseno2.jpg `
  --profile profiles/mug_11oz.json --output exports
```

## Pruebas

```powershell
python -m unittest discover -s tests -v
```

Las 16 pruebas cubren validación de imágenes, niveles de DPI, conversión de
unidades, acumulación y eliminación segura, capacidades por producto,
paginación sin superposición y exportación PDF/JSON sin sobrescritura.

## Arquitectura

```text
app.py
  ├── validator.py   # Preflight de formato y resolución
  ├── layout.py      # Imposición determinista y métricas de merma
  ├── exporter.py    # PDF y reporte JSON
  └── profiles/      # Configuración reutilizable por producto
```

Tecnologías: **Python**, **PySide6**, **Pillow** y **ReportLab**.

## Seguridad y privacidad

- Los originales se abren en modo lectura: nunca se sobrescriben ni eliminan.
- El botón “Eliminar” solo quita una imagen del pedido.
- Los reportes no registran rutas personales.
- El repositorio contiene únicamente imágenes demostrativas generadas.
- No controla impresoras, drivers ni dispositivos externos.

## Límites del MVP

Procesa imágenes JPG y PNG en RGB. CMYK, sangrado, marcas de corte, PDF de
entrada y anidado irregular quedan fuera del alcance actual.

## Autor

**Ivan Höger** — [@ivanxopz](https://github.com/ivanxopz)

## Licencia

[MIT](LICENSE)
