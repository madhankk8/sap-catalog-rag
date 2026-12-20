"""Rebuild the fictional material master deterministically."""

import csv
from pathlib import Path

PATH = Path(__file__).parent / "data/materials.csv"
# Family, application, five variants, base price in USD, unit
FAMILIES = [
    (
        "Deep groove ball bearing",
        "Motor shaft support",
        "6202 6203 6204 6205 6206",
        8,
        "EA",
    ),
    (
        "Stainless ball valve",
        "Process water isolation",
        "DN15 DN20 DN25 DN40 DN50",
        42,
        "EA",
    ),
    ("Induction motor", "Three phase conveyor drive", "0.75 1.5 2.2 4 5.5", 215, "EA"),
    ("Centrifugal pump", "Cooling water circulation", "10 20 30 40 50", 410, "EA"),
    ("Nitrile O-ring", "Hydraulic cylinder sealing", "12 16 20 25 32", 0.45, "EA"),
    ("Pleated filter cartridge", "Sediment removal", "1 5 10 25 50", 13, "EA"),
    ("Hex head bolt", "Zinc plated steel fastener", "M6 M8 M10 M12 M16", 0.16, "EA"),
    ("Copper power cable", "Low voltage wiring", "1.5 2.5 4 6 10", 1.2, "M"),
    ("Hydraulic oil", "Industrial press lubrication", "15 22 32 46 68", 4, "L"),
    ("Timing belt", "Synchronous power transmission", "300 400 500 600 700", 19, "EA"),
    ("Pressure gauge", "Boiler pressure monitoring", "4 6 10 16 25", 25, "EA"),
    ("Circuit breaker", "Overcurrent protection", "6 10 16 20 32", 17, "EA"),
    ("Pneumatic hose", "Compressed air supply", "4 6 8 10 12", 1.5, "M"),
    ("Safety glove", "Cut resistant hand protection", "XS S M L XL", 6, "PR"),
    ("Welding electrode", "Mild steel arc welding", "1.6 2 2.5 3.2 4", 5, "KG"),
    ("Steel sheet", "Cold rolled fabrication stock", "0.8 1 1.5 2 3", 1.1, "KG"),
    (
        "Solenoid valve",
        "Automated fluid control",
        "12VDC 24VDC 48VDC 110VAC 230VAC",
        55,
        "EA",
    ),
    ("Proximity sensor", "Inductive metal detection", "2 4 5 8 12", 36, "EA"),
    ("Inline fuse", "DC circuit protection", "1 2 3 5 10", 0.65, "EA"),
    ("Desiccant pouch", "Moisture control in packaging", "5 10 20 50 100", 0.1, "EA"),
]
FORMATS = [
    "{}",
    "{}",
    "{} kW",
    "{} m3/h",
    "{} mm ID",
    "{} micron",
    "{} x 40 mm",
    "{} mm2",
    "ISO VG {}",
    "{} mm pitch length",
    "0-{} bar",
    "{} A",
    "{} mm OD",
    "Size {}",
    "{} mm diameter",
    "{} mm thick",
    "{}",
    "{} mm range",
    "{} A",
    "{} g",
]


def generate(path=PATH):
    with path.open("w", newline="", encoding="utf8") as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(
            [
                "material_id",
                "description",
                "specification",
                "application",
                "material_type",
                "plant",
                "unit",
                "price_usd",
                "stock",
                "lead_days",
            ]
        )
        for i, (name, use, variants, price, unit) in enumerate(FAMILIES):
            for j, variant in enumerate(variants.split()):
                n = i * 5 + j
                kind = (
                    "ROH"
                    if i in (7, 15)
                    else "HIBE"
                    if i in (8, 13, 14, 19)
                    else "ERSA"
                )
                writer.writerow(
                    [
                        f"MAT-{100001 + n}",
                        name,
                        FORMATS[i].format(variant),
                        use,
                        kind,
                        ("P100", "P200", "P300")[n % 3],
                        unit,
                        f"{price * (1 + 0.35 * j):.2f}",
                        (37 * n + 12) % 101,
                        3 + n * 7 % 23,
                    ]
                )


if __name__ == "__main__":
    generate()
