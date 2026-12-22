"""Excel workbook generation."""

from __future__ import annotations

from io import BytesIO
from typing import Any

import pandas as pd


def create_workbook(data: pd.DataFrame, metadata: dict[str, Any]) -> bytes:
    """Return an Excel workbook with strategy rows and run inputs."""
    output = BytesIO()
    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        data.to_excel(writer, sheet_name="Backtest Data", index=False)
        pd.DataFrame(
            [{"Setting": key, "Value": value} for key, value in metadata.items()]
        ).to_excel(writer, sheet_name="Run Details", index=False)

        worksheet = writer.sheets["Backtest Data"]
        worksheet.freeze_panes = "A2"
        worksheet.auto_filter.ref = worksheet.dimensions
        for column_cells in worksheet.columns:
            width = min(
                max(len(str(cell.value or "")) for cell in column_cells) + 2,
                34,
            )
            worksheet.column_dimensions[column_cells[0].column_letter].width = width
    return output.getvalue()
