from openpyxl.styles import PatternFill, Font, Alignment
from openpyxl.utils import get_column_letter
from config import settings


def apply_excel_formatting(worksheet):
    """
    Aplica formato estándar a una hoja de Excel:
    - Header con color de fondo
    - Fuente en negrita y color blanco
    - Alineación centrada
    - Ancho de columna automático
    """
    header_fill = PatternFill(
        start_color=settings.STYLE_CONFIG["HEADER_COLOR"], 
        end_color=settings.STYLE_CONFIG["HEADER_COLOR"], 
        fill_type="solid"
    )
    header_font = Font(
        bold=True,
        color=settings.STYLE_CONFIG["FONT_COLOR"],
        size=settings.STYLE_CONFIG["FONT_SIZE"],
    )

    header_alignment = Alignment(horizontal="center", vertical="center")

    # Aplicar formato a la primera fila (headers)
    for col_num, cell in enumerate(worksheet[1], 1):
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = header_alignment

        # Ajustar ancho de columna
        column_letter = get_column_letter(col_num)
        worksheet.column_dimensions[column_letter].width = 15


def apply_excel_formatting_header2(worksheet):
    """
    Ap formato alternativo con HEADER_COLOR_2
    """
    header_fill = PatternFill(
        start_color=settings.STYLE_CONFIG["HEADER_COLOR_2"], 
        end_color=settings.STYLE_CONFIG["HEADER_COLOR_2"], 
        fill_type="solid"
    )
    header_font = Font(
        bold=True,
        color=settings.STYLE_CONFIG["FONT_COLOR"],
        size=settings.STYLE_CONFIG["FONT_SIZE"],
    )

    header_alignment = Alignment(horizontal="center", vertical="center")

    for col_num, cell in enumerate(worksheet[1], 1):
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = header_alignment

        column_letter = get_column_letter(col_num)
        worksheet.column_dimensions[column_letter].width = 15


def apply_excel_formatting_header3(worksheet):
    """
    Ap formato alternativo con HEADER_COLOR_3
    """
    header_fill = PatternFill(
        start_color=settings.STYLE_CONFIG["HEADER_COLOR_3"], 
        end_color=settings.STYLE_CONFIG["HEADER_COLOR_3"], 
        fill_type="solid"
    )
    header_font = Font(
        bold=True,
        color=settings.STYLE_CONFIG["FONT_COLOR"],
        size=settings.STYLE_CONFIG["FONT_SIZE"],
    )

    header_alignment = Alignment(horizontal="center", vertical="center")

    for col_num, cell in enumerate(worksheet[1], 1):
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = header_alignment

        column_letter = get_column_letter(col_num)
        worksheet.column_dimensions[column_letter].width = 15
