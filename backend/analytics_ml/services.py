"""Shared Analytics, DataFrame Extraction, and Multi-Format Report Export Services."""
import io
import pandas as pd
from django.http import HttpResponse
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from accounts.rbac import scope_consumers_queryset
from consumers.models import Consumer, ConsumptionRecord


def get_scoped_consumption_dataframe(
    user,
    organization_id=None,
    start_date=None,
    end_date=None,
    category=None,
) -> pd.DataFrame:
    """Fetch scoped ConsumptionRecord rows into a clean Pandas DataFrame for analytics/ML."""
    allowed_consumers = scope_consumers_queryset(user, Consumer.objects.all())
    if organization_id:
        allowed_consumers = allowed_consumers.filter(organization_id=organization_id)
    if category:
        allowed_consumers = allowed_consumers.filter(category=category)

    qs = ConsumptionRecord.objects.filter(consumer__in=allowed_consumers).select_related(
        "consumer", "consumer__service_area", "meter"
    )
    if start_date:
        qs = qs.filter(reading_date__gte=start_date)
    if end_date:
        qs = qs.filter(reading_date__lte=end_date)

    rows = qs.values(
        "id",
        "consumer__consumer_id",
        "consumer__full_name",
        "consumer__category",
        "consumer__household_type",
        "consumer__sanctioned_load_kw",
        "consumer__household_size",
        "consumer__district",
        "consumer__service_area__name",
        "meter__meter_id",
        "reading_date",
        "reading_time",
        "consumption_kwh",
        "tariff_rate",
        "estimated_cost",
        "temperature_c",
        "humidity_pct",
        "day_of_week",
        "is_weekend",
        "month",
        "year",
        "is_peak_hour",
    )
    df = pd.DataFrame.from_records(rows)
    if df.empty:
        return df

    df = df.rename(
        columns={
            "consumer__consumer_id": "consumer_id",
            "consumer__full_name": "consumer_name",
            "consumer__category": "consumer_category",
            "consumer__household_type": "household_type",
            "consumer__sanctioned_load_kw": "sanctioned_load_kw",
            "consumer__household_size": "household_size",
            "consumer__district": "district",
            "consumer__service_area__name": "service_area",
            "meter__meter_id": "meter_id",
        }
    )
    return df


def export_records_response(title: str, rows: list[dict], file_format: str = "csv", filename_prefix: str = "powerpulse_report") -> HttpResponse:
    """Export tabular report rows as CSV, Excel (.xlsx), or PDF."""
    df = pd.DataFrame(rows)
    fmt = file_format.lower()

    if fmt == "xlsx":
        buf = io.BytesIO()
        with pd.ExcelWriter(buf, engine="openpyxl") as writer:
            df.to_excel(writer, index=False, sheet_name="Report")
        buf.seek(0)
        resp = HttpResponse(
            buf.getvalue(),
            content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
        resp["Content-Disposition"] = f'attachment; filename="{filename_prefix}.xlsx"'
        return resp

    if fmt == "pdf":
        buf = io.BytesIO()
        doc = SimpleDocTemplate(buf, pagesize=landscape(A4), leftMargin=24, rightMargin=24, topMargin=28, bottomMargin=24)
        styles = getSampleStyleSheet()
        elements = [
            Paragraph(f"<b>PowerPulse - {title}</b>", styles["Title"]),
            Spacer(1, 10),
        ]
        if df.empty:
            elements.append(Paragraph("No records found for the selected report scope.", styles["Normal"]))
        else:
            # Cap columns/rows cleanly so PDF stays readable
            display_df = df.iloc[:120, :10].fillna("")
            table_data = [list(display_df.columns)] + [
                [str(v)[:34] for v in row] for row in display_df.to_numpy().tolist()
            ]
            tbl = Table(table_data, repeatRows=1)
            tbl.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0F3A68")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
                ("PADDING", (0, 0), (-1, -1), 4),
            ]))
            elements.append(tbl)
        doc.build(elements)
        buf.seek(0)
        resp = HttpResponse(buf.getvalue(), content_type="application/pdf")
        resp["Content-Disposition"] = f'attachment; filename="{filename_prefix}.pdf"'
        return resp

    resp = HttpResponse(content_type="text/csv")
    resp["Content-Disposition"] = f'attachment; filename="{filename_prefix}.csv"'
    df.to_csv(resp, index=False)
    return resp

def summarize_dataframe_coverage(df: pd.DataFrame) -> dict:
    """Summarize record span and unique consumer coverage for a scoped DataFrame."""
    if df.empty:
        return {"rows": 0, "consumers": 0, "start_date": None, "end_date": None}
    return {
        "rows": int(len(df)),
        "consumers": int(df["consumer_id"].nunique()) if "consumer_id" in df.columns else 0,
        "start_date": str(df["reading_date"].min()),
        "end_date": str(df["reading_date"].max()),
    }
