from django.shortcuts import render, redirect
from django.core.paginator import Paginator
from django.db.models import Sum
from datetime import date, timedelta

from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.pagesizes import letter
from reportlab.lib import colors
from django.http import HttpResponse

from rest_framework.decorators import api_view
from rest_framework.response import Response

from sklearn.linear_model import LinearRegression
from sklearn.metrics import r2_score
import numpy as np

from .models import WasteCollection, WasteType, Barangay, Landfill
from .forms import BarangayForm, WasteTypeForm, WasteCollectionForm, LandfillForm


# ─────────────────────────────────────────────
# REPORT
# ─────────────────────────────────────────────

from io import BytesIO
from datetime import date
from django.db.models import Sum, Count, Avg, Max, Min
from django.db.models.functions import TruncMonth
from django.http import HttpResponse

from reportlab.lib.pagesizes import letter
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
    PageBreak, HRFlowable, KeepTogether,
)
from reportlab.lib.enums import TA_CENTER, TA_RIGHT, TA_LEFT

from .models import WasteCollection, WasteType, Barangay, Landfill

# ─────────────────────────────────────────────────────────────
# CONSTANTS
# ─────────────────────────────────────────────────────────────

GREEN_DARK   = colors.HexColor('#1b4332')
GREEN_MID    = colors.HexColor('#2d6a4f')
GREEN_LIGHT  = colors.HexColor('#40916c')
GREEN_PALE   = colors.HexColor('#d8f3dc')
GREEN_ALT    = colors.HexColor('#e8f5e9')
WHITE        = colors.white
GREY_LINE    = colors.HexColor('#cccccc')
GREY_TEXT    = colors.HexColor('#555555')
ORANGE       = colors.HexColor('#e65100')
RED_WARN     = colors.HexColor('#c62828')

PAGE_W, PAGE_H = letter
MARGIN = 0.75 * inch


# ─────────────────────────────────────────────────────────────
# STYLES
# ─────────────────────────────────────────────────────────────

def build_styles():
    base = getSampleStyleSheet()

    styles = {
        'cover_title': ParagraphStyle(
            'cover_title',
            fontSize=28, leading=34, textColor=WHITE,
            fontName='Helvetica-Bold', alignment=TA_CENTER,
        ),
        'cover_sub': ParagraphStyle(
            'cover_sub',
            fontSize=13, leading=18, textColor=GREEN_PALE,
            fontName='Helvetica', alignment=TA_CENTER,
        ),
        'cover_meta': ParagraphStyle(
            'cover_meta',
            fontSize=10, leading=14, textColor=GREEN_PALE,
            fontName='Helvetica', alignment=TA_CENTER,
        ),
        'section': ParagraphStyle(
            'section',
            fontSize=13, leading=18, textColor=GREEN_DARK,
            fontName='Helvetica-Bold', spaceAfter=4,
        ),
        'body': ParagraphStyle(
            'body',
            fontSize=10, leading=14, textColor=colors.HexColor('#222222'),
            fontName='Helvetica', spaceAfter=4,
        ),
        'caption': ParagraphStyle(
            'caption',
            fontSize=9, leading=12, textColor=GREY_TEXT,
            fontName='Helvetica-Oblique', alignment=TA_CENTER, spaceBefore=4,
        ),
        'insight': ParagraphStyle(
            'insight',
            fontSize=10, leading=15, textColor=colors.HexColor('#1a2e22'),
            fontName='Helvetica', leftIndent=12, rightIndent=12,
            borderPad=8,
        ),
        'kpi_label': ParagraphStyle(
            'kpi_label',
            fontSize=8, leading=10, textColor=GREY_TEXT,
            fontName='Helvetica-Bold', alignment=TA_CENTER,
        ),
        'kpi_value': ParagraphStyle(
            'kpi_value',
            fontSize=18, leading=22, textColor=GREEN_DARK,
            fontName='Helvetica-Bold', alignment=TA_CENTER,
        ),
        'warn': ParagraphStyle(
            'warn',
            fontSize=10, leading=14, textColor=RED_WARN,
            fontName='Helvetica-Bold',
        ),
    }
    return styles


# ─────────────────────────────────────────────────────────────
# HELPERS
# ─────────────────────────────────────────────────────────────

def section_header(text, styles):
    """Returns a styled section header + divider as a list of flowables."""
    return [
        Spacer(1, 10),
        Paragraph(text, styles['section']),
        HRFlowable(width='100%', thickness=1.5, color=GREEN_LIGHT, spaceAfter=8),
    ]


def base_table_style(header_color=None):
    hc = header_color or GREEN_DARK
    return TableStyle([
        ('BACKGROUND',   (0, 0), (-1,  0), hc),
        ('TEXTCOLOR',    (0, 0), (-1,  0), WHITE),
        ('FONTNAME',     (0, 0), (-1,  0), 'Helvetica-Bold'),
        ('FONTSIZE',     (0, 0), (-1,  0), 9),
        ('ROWBACKGROUNDS',(0, 1),(-1, -1), [WHITE, GREEN_ALT]),
        ('FONTNAME',     (0, 1), (-1, -1), 'Helvetica'),
        ('FONTSIZE',     (0, 1), (-1, -1), 9),
        ('GRID',         (0, 0), (-1, -1), 0.4, GREY_LINE),
        ('TOPPADDING',   (0, 0), (-1, -1), 5),
        ('BOTTOMPADDING',(0, 0), (-1, -1), 5),
        ('LEFTPADDING',  (0, 0), (-1, -1), 8),
        ('RIGHTPADDING', (0, 0), (-1, -1), 8),
        ('VALIGN',       (0, 0), (-1, -1), 'MIDDLE'),
    ])


def kpi_table(kpis, styles):
    """
    Renders a row of KPI cards.
    kpis: list of (label, value) tuples  (max 4 per row looks best)
    """
    cell_w = (PAGE_W - 2 * MARGIN) / len(kpis)
    labels = [Paragraph(k[0], styles['kpi_label']) for k in kpis]
    values = [Paragraph(str(k[1]), styles['kpi_value']) for k in kpis]

    t = Table(
        [labels, values],
        colWidths=[cell_w] * len(kpis),
        rowHeights=[20, 36],
    )
    t.setStyle(TableStyle([
        ('BACKGROUND',    (0, 0), (-1, -1), GREEN_PALE),
        ('LINEBELOW',     (0, 0), (-1,  0), 0.5, GREEN_LIGHT),
        ('TOPPADDING',    (0, 0), (-1, -1), 6),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
        ('LEFTPADDING',   (0, 0), (-1, -1), 4),
        ('RIGHTPADDING',  (0, 0), (-1, -1), 4),
        ('BOX',           (0, 0), (-1, -1), 1,   GREEN_LIGHT),
        ('INNERGRID',     (0, 0), (-1, -1), 0.5, GREEN_LIGHT),
        ('VALIGN',        (0, 0), (-1, -1), 'MIDDLE'),
    ]))
    return t


# ─────────────────────────────────────────────────────────────
# PAGE TEMPLATE  (footer + page numbers)
# ─────────────────────────────────────────────────────────────

def _footer(canvas, doc):
    canvas.saveState()
    canvas.setFont('Helvetica', 8)
    canvas.setFillColor(GREY_TEXT)
    canvas.drawString(MARGIN, 0.45 * inch, "WasteWise Analytics — Confidential")
    canvas.drawRightString(
        PAGE_W - MARGIN, 0.45 * inch,
        f"Page {doc.page}"
    )
    canvas.setStrokeColor(GREY_LINE)
    canvas.setLineWidth(0.5)
    canvas.line(MARGIN, 0.55 * inch, PAGE_W - MARGIN, 0.55 * inch)
    canvas.restoreState()


# ─────────────────────────────────────────────────────────────
# COVER PAGE
# ─────────────────────────────────────────────────────────────

def build_cover(elements, styles, date_range):
    # Dark green cover band — approximated with a coloured table
    cover_data = [[
        Paragraph("WasteWise", styles['cover_title']),
    ]]
    cover = Table(cover_data, colWidths=[PAGE_W - 2 * MARGIN])
    cover.setStyle(TableStyle([
        ('BACKGROUND',    (0, 0), (-1, -1), GREEN_DARK),
        ('TOPPADDING',    (0, 0), (-1, -1), 36),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
        ('LEFTPADDING',   (0, 0), (-1, -1), 0),
        ('RIGHTPADDING',  (0, 0), (-1, -1), 0),
    ]))
    elements.append(cover)

    sub_data = [[Paragraph("Analytics Report", styles['cover_sub'])]]
    sub = Table(sub_data, colWidths=[PAGE_W - 2 * MARGIN])
    sub.setStyle(TableStyle([
        ('BACKGROUND',    (0, 0), (-1, -1), GREEN_DARK),
        ('TOPPADDING',    (0, 0), (-1, -1), 4),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 36),
    ]))
    elements.append(sub)

    elements.append(Spacer(1, 24))
    elements.append(Paragraph(f"Reporting Period: {date_range}", styles['cover_meta'].clone(
        'cover_meta2', textColor=GREY_TEXT, fontSize=11)))
    elements.append(Paragraph(f"Generated: {date.today().strftime('%B %d, %Y')}", ParagraphStyle(
        'gen_date', fontSize=10, textColor=GREY_TEXT,
        fontName='Helvetica', alignment=TA_CENTER, spaceBefore=4)))
    elements.append(Spacer(1, 8))
    elements.append(HRFlowable(width='60%', thickness=1, color=GREEN_LIGHT,
                               hAlign='CENTER', spaceAfter=8))
    elements.append(Paragraph(
        "This report presents an overview of waste collection data, barangay performance, "
        "waste composition, landfill capacity, and actionable recommendations.",
        ParagraphStyle('intro', fontSize=10, leading=15, textColor=GREY_TEXT,
                       fontName='Helvetica', alignment=TA_CENTER,
                       leftIndent=40, rightIndent=40)
    ))
    elements.append(PageBreak())


# ─────────────────────────────────────────────────────────────
# MAIN VIEW
# ─────────────────────────────────────────────────────────────

def generate_report(request):
    response = HttpResponse(content_type='application/pdf')
    response['Content-Disposition'] = (
        f'attachment; filename="wastewise_report_{date.today()}.pdf"'
    )

    buf = BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=letter,
        leftMargin=MARGIN, rightMargin=MARGIN,
        topMargin=MARGIN, bottomMargin=0.9 * inch,
    )
    styles  = build_styles()
    elements = []

    # ── 0. DATA QUERIES ───────────────────────────────────────

    total_waste   = WasteCollection.objects.aggregate(total=Sum('waste_volume'))['total'] or 0
    total_records = WasteCollection.objects.count()
    active_barangays = Barangay.objects.filter(status='active').count()

    top_barangays = (
        Barangay.objects
        .annotate(total=Sum('collections__waste_volume'))
        .filter(total__isnull=False)
        .order_by('-total')[:5]
    )

    waste_types = (
        WasteType.objects
        .annotate(total=Sum('collections__waste_volume'))
        .filter(total__isnull=False)
        .order_by('-total')
    )

    monthly_trend = (
        WasteCollection.objects
        .annotate(month=TruncMonth('collection_date'))
        .values('month')
        .annotate(total=Sum('waste_volume'), records=Count('pk'))
        .order_by('month')
    )

    weather_breakdown = (
        WasteCollection.objects
        .values('weather_condition')
        .annotate(total=Sum('waste_volume'), count=Count('pk'))
        .order_by('-total')
    )

    landfills = Landfill.objects.all()

    recent_collections = (
        WasteCollection.objects
        .select_related('barangay', 'waste_type')
        .order_by('-collection_date')[:10]
    )

    # Date range label
    dates = WasteCollection.objects.aggregate(
        first=Min('collection_date'), last=Max('collection_date')
    )
    if dates['first'] and dates['last']:
        date_range = (
            f"{dates['first'].strftime('%b %d, %Y')} – "
            f"{dates['last'].strftime('%b %d, %Y')}"
        )
    else:
        date_range = "All Time"

    # ── 1. COVER PAGE ─────────────────────────────────────────
    build_cover(elements, styles, date_range)

    # ── 2. SUMMARY KPIs ───────────────────────────────────────
    elements += section_header("Executive Summary", styles)

    elements.append(kpi_table([
        ("Total Waste Collected", f"{total_waste:,.2f} kg"),
        ("Collection Records",    f"{total_records:,}"),
        ("Active Barangays",      f"{active_barangays}"),
        ("Landfill Sites",        f"{landfills.count()}"),
    ], styles))
    elements.append(Spacer(1, 14))

    avg_per_record = (total_waste / total_records) if total_records else 0
    elements.append(Paragraph(
        f"Over the reporting period, WasteWise logged <b>{total_records:,} collection records</b> "
        f"across <b>{active_barangays} active barangays</b>, totalling "
        f"<b>{total_waste:,.2f} kg</b> of waste. "
        f"The average volume per collection record was <b>{avg_per_record:.2f} kg</b>.",
        styles['body']
    ))

    # ── 3. TOP BARANGAYS ──────────────────────────────────────
    if top_barangays:
        elements += section_header("Top 5 Barangays by Waste Volume", styles)

        table_data = [['#', 'Barangay', 'Total Volume (kg)', 'Share (%)']]
        for i, b in enumerate(top_barangays, 1):
            share = (float(b.total) / float(total_waste) * 100) if total_waste else 0
            table_data.append([
                str(i),
                b.barangay_name,
                f"{b.total:,.2f}",
                f"{share:.1f}%",
            ])

        t = Table(table_data, colWidths=[30, 250, 140, 90])
        ts = base_table_style()
        ts.add('ALIGN', (0, 0), (0, -1), 'CENTER')
        ts.add('ALIGN', (2, 0), (-1, -1), 'RIGHT')
        t.setStyle(ts)
        elements.append(KeepTogether([t]))
        elements.append(Paragraph(
            "Table 1 — Top 5 barangays ranked by total waste collected.", styles['caption']
        ))

    # ── 4. WASTE BY CATEGORY ──────────────────────────────────
    if waste_types:
        elements += section_header("Waste Composition by Category", styles)

        table_data = [['Category', 'Waste Name', 'Total (kg)', 'Share (%)']]
        for w in waste_types:
            share = (float(w.total) / float(total_waste) * 100) if total_waste else 0
            table_data.append([
                w.get_category_display() if hasattr(w, 'get_category_display') else (w.category or '—'),
                w.waste_name or '—',
                f"{w.total:,.2f}",
                f"{share:.1f}%",
            ])

        t = Table(table_data, colWidths=[130, 190, 110, 80])
        ts = base_table_style(GREEN_MID)
        ts.add('ALIGN', (2, 0), (-1, -1), 'RIGHT')
        t.setStyle(ts)
        elements.append(KeepTogether([t]))
        elements.append(Paragraph(
            "Table 2 — Waste volume grouped by waste type and category.", styles['caption']
        ))

    # ── 5. MONTHLY TREND ──────────────────────────────────────
    if monthly_trend:
        elements += section_header("Monthly Collection Trend", styles)

        table_data = [['Month', 'Total Waste (kg)', 'Records', 'Avg per Record (kg)']]
        prev = None
        for row in monthly_trend:
            avg = float(row['total']) / row['records'] if row['records'] else 0
            delta = ""
            if prev is not None:
                diff = float(row['total']) - float(prev)
                delta = f"  ({'↑' if diff >= 0 else '↓'} {abs(diff):,.1f})"
            table_data.append([
                row['month'].strftime('%B %Y'),
                f"{row['total']:,.2f}{delta}",
                str(row['records']),
                f"{avg:.2f}",
            ])
            prev = row['total']

        t = Table(table_data, colWidths=[120, 180, 80, 130])
        ts = base_table_style(GREEN_LIGHT)
        ts.add('ALIGN', (1, 0), (-1, -1), 'RIGHT')
        t.setStyle(ts)
        elements.append(KeepTogether([t]))
        elements.append(Paragraph(
            "Table 3 — Monthly waste totals with month-on-month delta.", styles['caption']
        ))

    # ── 6. WEATHER BREAKDOWN ──────────────────────────────────
    WEATHER_LABEL = {'sunny': '☀ Sunny', 'rainy': '🌧 Rainy', 'cloudy': '☁ Cloudy'}

    if weather_breakdown:
        elements += section_header("Collection by Weather Condition", styles)

        table_data = [['Weather', 'Total Waste (kg)', 'Records', 'Share (%)']]
        for row in weather_breakdown:
            label = WEATHER_LABEL.get(row['weather_condition'] or '', row['weather_condition'] or '—')
            share = (float(row['total']) / float(total_waste) * 100) if total_waste else 0
            table_data.append([
                label,
                f"{row['total']:,.2f}",
                str(row['count']),
                f"{share:.1f}%",
            ])

        t = Table(table_data, colWidths=[120, 160, 100, 130])
        ts = base_table_style()
        ts.add('ALIGN', (1, 0), (-1, -1), 'RIGHT')
        t.setStyle(ts)
        elements.append(KeepTogether([t]))
        elements.append(Paragraph(
            "Table 4 — Waste collection volume grouped by weather at time of collection.",
            styles['caption']
        ))

    # ── 7. LANDFILL STATUS ────────────────────────────────────
    if landfills.exists():
        elements += section_header("Landfill Capacity Status", styles)

        table_data = [['Landfill', 'Total Capacity (kg)', 'Current Usage (kg)',
                       'Remaining (kg)', 'Usage %', 'Status']]
        for lf in landfills:
            pct    = lf.usage_percentage
            status = "⚠ Critical" if lf.is_critical else ("● Moderate" if pct >= 50 else "● Normal")
            table_data.append([
                lf.landfill_name,
                f"{lf.total_capacity:,.0f}",
                f"{lf.current_usage:,.0f}",
                f"{lf.remaining_capacity:,.0f}",
                f"{pct:.1f}%",
                status,
            ])

        t = Table(table_data, colWidths=[100, 100, 100, 90, 65, 75])
        ts = base_table_style(colors.HexColor('#37474f'))
        ts.add('ALIGN', (1, 0), (-1, -1), 'RIGHT')
        # Highlight critical rows red
        for i, lf in enumerate(landfills, 1):
            if lf.is_critical:
                ts.add('TEXTCOLOR', (5, i), (5, i), RED_WARN)
                ts.add('FONTNAME',  (5, i), (5, i), 'Helvetica-Bold')
        t.setStyle(ts)
        elements.append(KeepTogether([t]))
        elements.append(Paragraph(
            "Table 5 — Current landfill capacity utilisation. Sites above 85% are marked Critical.",
            styles['caption']
        ))

    # ── 8. RECENT COLLECTIONS ────────────────────────────────
    if recent_collections:
        elements.append(PageBreak())
        elements += section_header("Recent Collection Records (Last 10)", styles)

        table_data = [['Date', 'Barangay', 'Waste Type', 'Volume (kg)', 'Weather']]
        for c in recent_collections:
            table_data.append([
                c.collection_date.strftime('%b %d, %Y') if c.collection_date else '—',
                c.barangay.barangay_name if c.barangay else '—',
                c.waste_type.waste_name if c.waste_type else '—',
                f"{c.waste_volume:,.2f}" if c.waste_volume else '—',
                WEATHER_LABEL.get(c.weather_condition or '', c.weather_condition or '—'),
            ])

        t = Table(table_data, colWidths=[90, 130, 130, 90, 80])
        ts = base_table_style()
        ts.add('ALIGN', (3, 0), (3, -1), 'RIGHT')
        t.setStyle(ts)
        elements.append(KeepTogether([t]))
        elements.append(Paragraph(
            "Table 6 — Most recent 10 waste collection entries.", styles['caption']
        ))

    # ── 9. INSIGHTS & RECOMMENDATIONS ───────────────────────
    elements += section_header("Insights & Recommendations", styles)

    top_b = top_barangays.first() if top_barangays else None
    top_w = waste_types.first() if waste_types else None
    critical_lf = [lf for lf in landfills if lf.is_critical]

    insights = []

    # Barangay insight
    if top_b:
        share = (float(top_b.total) / float(total_waste) * 100) if total_waste else 0
        insights.append(
            f"<b>High-Volume Barangay:</b> {top_b.barangay_name} accounts for {share:.1f}% "
            f"of total waste. Prioritise scheduling additional collection trucks for this area."
        )

    # Waste type insight
    if top_w:
        cat = top_w.get_category_display() if hasattr(top_w, 'get_category_display') else top_w.category
        insights.append(
            f"<b>Dominant Waste Type:</b> {top_w.waste_name} ({cat}) is the highest-volume waste stream. "
            f"{'Consider expanding composting programmes.' if 'bio' in (top_w.category or '') else 'Review recycling infrastructure for this material.'}"
        )

    # Monthly trend insight
    trend_data = list(monthly_trend)
    if len(trend_data) >= 2:
        first_val = float(trend_data[0]['total'])
        last_val  = float(trend_data[-1]['total'])
        pct_change = ((last_val - first_val) / first_val * 100) if first_val else 0
        direction = "increased" if pct_change >= 0 else "decreased"
        insights.append(
            f"<b>Monthly Trend:</b> Waste volumes have {direction} by "
            f"{abs(pct_change):.1f}% from {trend_data[0]['month'].strftime('%B %Y')} "
            f"to {trend_data[-1]['month'].strftime('%B %Y')}."
        )

    # Landfill insight
    if critical_lf:
        names = ', '.join(lf.landfill_name for lf in critical_lf)
        insights.append(
            f"<b>⚠ Landfill Alert:</b> {names} {'is' if len(critical_lf)==1 else 'are'} "
            f"above 85% capacity. Immediate action is required — consider diverting waste "
            f"to alternative facilities or accelerating a capacity expansion plan."
        )
    else:
        insights.append(
            "<b>Landfill Status:</b> All landfill sites are within acceptable capacity limits. "
            "Continue regular monitoring to avoid unexpected overflows."
        )

    # General recommendation
    insights.append(
        "<b>General Recommendation:</b> Continued monitoring, barangay-level reporting, "
        "and data-driven collection scheduling are recommended to optimise operational efficiency "
        "and extend landfill lifespan."
    )

    for text in insights:
        # Light green highlight box
        box_data = [[Paragraph(f"• {text}", styles['insight'])]]
        box = Table(box_data, colWidths=[PAGE_W - 2 * MARGIN - 2])
        box.setStyle(TableStyle([
            ('BACKGROUND',    (0, 0), (-1, -1), GREEN_PALE),
            ('BOX',           (0, 0), (-1, -1), 0.5, GREEN_LIGHT),
            ('TOPPADDING',    (0, 0), (-1, -1), 8),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
            ('LEFTPADDING',   (0, 0), (-1, -1), 10),
            ('RIGHTPADDING',  (0, 0), (-1, -1), 10),
        ]))
        elements.append(box)
        elements.append(Spacer(1, 6))

    # ── 10. BUILD ────────────────────────────────────────────
    doc.build(elements, onFirstPage=_footer, onLaterPages=_footer)

    pdf = buf.getvalue()
    buf.close()
    response.write(pdf)
    return response

# ─────────────────────────────────────────────
# ADD DATA
# ─────────────────────────────────────────────

def add_data(request):
    barangay_form = BarangayForm()
    waste_type_form = WasteTypeForm()
    collection_form = WasteCollectionForm()
    landfill_form = LandfillForm()

    if request.method == 'POST':
        form_type = request.POST.get('form_type')
        form_map = {
            'barangay': BarangayForm,
            'waste_type': WasteTypeForm,
            'collection': WasteCollectionForm,
            'landfill': LandfillForm,
        }
        FormClass = form_map.get(form_type)
        if FormClass:
            form = FormClass(request.POST)
            if form.is_valid():
                form.save()
                return redirect('add_data')

    context = {
        'barangay_form': barangay_form,
        'waste_type_form': waste_type_form,
        'collection_form': collection_form,
        'landfill_form': landfill_form,
        'barangays': Paginator(Barangay.objects.all(), 5).get_page(request.GET.get('barangay_page')),
        'waste_types': Paginator(WasteType.objects.all(), 5).get_page(request.GET.get('waste_type_page')),
        'collections': Paginator(
            WasteCollection.objects.select_related('barangay', 'waste_type').order_by('-collection_date'), 10
        ).get_page(request.GET.get('collection_page')),
        'landfills': Paginator(Landfill.objects.all(), 5).get_page(request.GET.get('landfill_page')),
    }
    return render(request, 'add_data.html', context)


# ─────────────────────────────────────────────
# PAGE VIEWS
# ─────────────────────────────────────────────

def dashboard(request):
    total_waste_today = WasteCollection.objects.filter(
        collection_date=date.today()
    ).aggregate(total=Sum('waste_volume'))['total'] or 0

    high_barangay = Barangay.objects.annotate(
        total=Sum('collections__waste_volume')
    ).order_by('-total').first()

    common_waste = WasteType.objects.annotate(
        total=Sum('collections__waste_volume')
    ).order_by('-total').first()

    context = {
        'total_waste_today': total_waste_today,
        'high_barangay': high_barangay,
        'common_waste': common_waste,
    }
    return render(request, 'dashboard.html', context)


def descriptive_page(request):
    return render(request, 'descriptive.html')


def trend_page(request):
    return render(request, 'trend.html')


def forecast_page(request):
    return render(request, 'forecast.html')


# ─────────────────────────────────────────────
# APIS
# ─────────────────────────────────────────────

@api_view(['GET'])
def descriptive_api(request):
    barangays = Barangay.objects.annotate(
        total=Sum('collections__waste_volume')
    ).filter(total__isnull=False)

    waste_types = WasteType.objects.annotate(
        total=Sum('collections__waste_volume')
    ).filter(total__isnull=False)

    today_waste = WasteCollection.objects.filter(
        collection_date=date.today()
    ).aggregate(total=Sum('waste_volume'))['total'] or 0

    today = date.today()
    this_week_start = today - timedelta(days=7)
    last_week_start = today - timedelta(days=14)
    last_week_end = today - timedelta(days=7)

    this_week = WasteCollection.objects.filter(
        collection_date__range=[this_week_start, today]
    ).aggregate(total=Sum('waste_volume'))['total'] or 0

    last_week = WasteCollection.objects.filter(
        collection_date__range=[last_week_start, last_week_end]
    ).aggregate(total=Sum('waste_volume'))['total'] or 0

    growth_rate = ((this_week - last_week) / last_week * 100) if last_week > 0 else 0

    return Response({
        'barangay': {
            'labels': [b.barangay_name for b in barangays],
            'values': [float(b.total or 0) for b in barangays],
        },
        'waste_type': {
            'labels': [w.waste_name or w.category for w in waste_types],
            'values': [float(w.total or 0) for w in waste_types],
        },
        'today_waste': float(today_waste),
        'growth_rate': round(growth_rate, 2),
    })


@api_view(['GET'])
def trend_api(request):
    data = WasteCollection.objects.extra(
        select={'month': "strftime('%%Y-%%m', collection_date)"}
    ).values('month').annotate(
        total=Sum('waste_volume')
    ).order_by('month')

    labels = [d['month'] for d in data]
    values = [float(d['total'] or 0) for d in data]

    growth = 0
    if len(values) > 1 and values[0] != 0:
        growth = ((values[-1] - values[0]) / values[0]) * 100

    return Response({
        'labels': labels,
        'values': values,
        'growth_rate': round(growth, 2),
    })


@api_view(['GET'])
def forecast_api(request):
    data = list(
        WasteCollection.objects.values('collection_date')
        .annotate(total=Sum('waste_volume'))
        .order_by('collection_date')
    )

    if len(data) < 2:
        return Response({'historical_labels': [], 'historical_values': [], 'forecast_labels': [], 'forecast_values': [], 'landfill_capacity': 0, 'landfill_usage': 0, 'r2_score': 0})

    y = np.array([float(d['total']) for d in data])
    X = np.arange(len(y)).reshape(-1, 1)

    model = LinearRegression()
    model.fit(X, y)

    y_pred_train = model.predict(X)
    score = round(r2_score(y, y_pred_train) * 100, 1)

    future_days = 7
    future_X = np.arange(len(y), len(y) + future_days).reshape(-1, 1)
    predictions = model.predict(future_X)

    last_date = data[-1]['collection_date']
    future_labels = [
        str(last_date + timedelta(days=i + 1))
        for i in range(future_days)
    ]

    total_capacity = Landfill.objects.aggregate(total=Sum('total_capacity'))['total'] or 0
    current_usage = Landfill.objects.aggregate(total=Sum('current_usage'))['total'] or 0

    return Response({
        'historical_labels': [str(d['collection_date']) for d in data],
        'historical_values': y.tolist(),
        'forecast_labels': future_labels,
        'forecast_values': [max(0, round(v, 2)) for v in predictions.tolist()],
        'landfill_capacity': float(total_capacity),
        'landfill_usage': float(current_usage),
        'r2_score': score,
    })