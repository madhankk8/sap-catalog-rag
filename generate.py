"""Build the synthetic field dictionary from illustrative SAP-style definitions."""

import csv
from pathlib import Path

PATH = Path(__file__).parent / "data/metadata.csv"
FIELDS = [
    "table",
    "field",
    "module",
    "entity",
    "business_name",
    "definition",
    "data_type",
    "example",
]
# Examples are fictional, with no customer or company extracts.
SOURCE = """@MARA|MM|General material data
MATNR|Material number|Identifies a product across plants and storage locations.|CHAR|M-1042
MTART|Material type|Classifies a material for processing such as raw material or finished product.|CHAR|ROH
MATKL|Material group|Groups similar products for spend reporting and purchasing analysis.|CHAR|FASTENERS
MEINS|Base unit of measure|Unit used to manage material inventory quantities.|UNIT|EA
BRGEW|Gross weight|Mass of a product including its packaging.|QUAN|12.5
NTGEW|Net weight|Mass of a product excluding packaging.|QUAN|11.8
GEWEI|Weight unit|Unit for gross and net material weights.|UNIT|KG
ERSDA|Material creation date|Day the material master record was first created.|DATS|20250401
MSTAE|Cross-plant material status|Restricts how the product may be used across all plants.|CHAR|01
BISMT|Old material number|Legacy product identifier used before migration.|CHAR|LEG-42
@MARC|MM|Plant material planning
MATNR|Plant material number|Identifies the product whose planning settings apply at this plant.|CHAR|M-1042
WERKS|Planning plant|Identifies the site where this material is planned.|CHAR|P100
DISMM|MRP type|Determines the material requirements planning procedure.|CHAR|PD
DISPO|MRP controller|Identifies the planner responsible for material replenishment.|CHAR|A01
BESKZ|Procurement type|Indicates in-house production or external purchasing for a material.|CHAR|F
PLIFZ|Planned delivery time|Expected number of calendar days to procure the product externally.|DEC|14
EISBE|Safety stock|Buffer quantity held to protect against supply or demand fluctuations.|QUAN|50
MINBE|Reorder point|Inventory threshold that triggers replenishment planning.|QUAN|120
DISLS|Lot sizing procedure|Determines how planning calculates the replenishment batch size.|CHAR|EX
WEBAZ|Goods receipt processing time|Working days needed after receipt before stock becomes available.|DEC|2
@MARD|MM|Storage location inventory
MATNR|Inventory material number|Identifies the product counted at a storage location.|CHAR|M-1042
WERKS|Inventory plant|Identifies the site holding storage location stock.|CHAR|P100
LGORT|Storage location|Identifies a stock holding area within a plant.|CHAR|A010
LABST|Unrestricted-use stock|Quantity available for normal consumption at a storage location.|QUAN|240
INSME|Quality inspection stock|Quantity waiting for quality approval at a storage location.|QUAN|18
SPEME|Blocked stock|Quantity prevented from normal use at a storage location.|QUAN|6
UMLME|Stock in transfer|Quantity moving between storage locations within the plant.|QUAN|20
LGPBE|Storage bin|Physical shelf or bin where the product is kept.|CHAR|B-12
LFGJA|Inventory fiscal year|Current fiscal year for the location stock period.|NUMC|2025
LFMON|Inventory posting period|Current accounting period for storage location stock.|NUMC|04
@EKKO|MM|Purchasing document header
EBELN|Purchasing document number|Identifies the purchase order at header level.|CHAR|4500000123
BUKRS|Purchasing company code|Legal accounting unit responsible for the purchasing document.|CHAR|C100
BSART|Purchasing document type|Classifies the order such as a standard purchase order.|CHAR|NB
LIFNR|Order supplier|Vendor number of the party supplying the purchase order.|CHAR|V1007
EKORG|Purchasing organization|Unit negotiating procurement terms with suppliers.|CHAR|O100
EKGRP|Purchasing group|Buyer team responsible for the purchasing document.|CHAR|B01
WAERS|Purchase order currency|Currency used for amounts in the purchasing document.|CUKY|USD
BEDAT|Purchasing document date|Date assigned to the purchase order header.|DATS|20250402
ZTERM|Supplier payment terms|Key controlling due dates and discounts on the purchase order.|CHAR|Z030
INCO1|Incoterms classification|Trade term allocating shipping responsibilities on a purchase order.|CHAR|FOB
@EKPO|MM|Purchase order item
EBELN|Item purchasing document number|Links a purchase order line to its header.|CHAR|4500000123
EBELP|Purchase order item number|Identifies a line within a purchasing document.|NUMC|00010
MATNR|Ordered material number|Product identifier on the purchase order line.|CHAR|M-1042
TXZ01|Purchase order short text|Brief description of the item being purchased.|CHAR|Steel bolt
WERKS|Receiving plant|Site that will receive the ordered goods.|CHAR|P100
MENGE|Purchase order quantity|Number of units ordered from the supplier on this line.|QUAN|150
MEINS|Order unit|Unit in which the purchase order item quantity is expressed.|UNIT|EA
NETPR|Net purchase price|Net amount charged per price unit for a purchase order item.|CURR|25.00
PEINH|Purchase price unit|Number of units covered by the quoted net purchase price.|DEC|10
NETWR|Purchase order item net value|Total net amount for the purchase order line in document currency.|CURR|375.00
@VBAK|SD|Sales document header
VBELN|Sales document number|Identifies the sales order at header level.|CHAR|0005000100
AUART|Sales document type|Classifies the sales transaction such as a standard order.|CHAR|OR
VKORG|Sales organization|Organizational unit responsible for selling goods or services.|CHAR|S100
VTWEG|Distribution channel|Route used to sell products to customers.|CHAR|10
SPART|Division|Product line responsible for the sales document.|CHAR|01
KUNNR|Sold-to party|Customer number of the party placing the sales order.|CHAR|C2042
AUDAT|Sales document date|Business date assigned to the customer order.|DATS|20250403
NETWR|Sales order net value|Total net amount of the sales document before tax.|CURR|960.00
WAERK|Sales document currency|Currency used for sales order amounts.|CUKY|USD
BSTNK|Customer purchase order reference|External order number provided by the buyer.|CHAR|REF-203
@VBAP|SD|Sales document item
VBELN|Item sales document number|Links a sales order line to its header.|CHAR|0005000100
POSNR|Sales item number|Identifies a line within a sales document.|NUMC|000010
MATNR|Sold material number|Product identifier on the sales order line.|CHAR|M-1042
ARKTX|Sales item description|Short text describing the product sold to the customer.|CHAR|Steel bolt
KWMENG|Sales order quantity|Cumulative quantity requested by the customer in sales units.|QUAN|80
VRKME|Sales unit|Unit used to express the sales order line quantity.|UNIT|EA
NETWR|Sales item net value|Net amount for a single sales order line.|CURR|960.00
NETPR|Net sales price|Sales price per pricing unit for the customer order item.|CURR|12.00
WERKS|Delivering plant|Site fulfilling the sales order item.|CHAR|P100
PSTYV|Sales item category|Controls how the sales line is processed for delivery and billing.|CHAR|TAN
@BKPF|FI|Accounting document header
BUKRS|Accounting company code|Identifies the legal entity whose books contain the financial document.|CHAR|C100
BELNR|Accounting document number|Identifies a journal entry within company code and fiscal year.|CHAR|1900000021
GJAHR|Accounting fiscal year|Financial year assigned to the journal entry.|NUMC|2025
BLART|Accounting document type|Classifies the journal entry such as a vendor invoice.|CHAR|KR
BLDAT|Document date|Date printed on the original source document such as an invoice.|DATS|20250404
BUDAT|Posting date|Determines the accounting period when the transaction affects the ledger.|DATS|20250407
CPUDT|Entry date|Day the financial document was entered into the system.|DATS|20250408
WAERS|Accounting document currency|Currency in which the journal entry was recorded.|CUKY|EUR
XBLNR|Reference document number|External reference such as the supplier invoice number.|CHAR|INV-024
BKTXT|Document header text|Short note describing the entire accounting entry.|CHAR|April supplies
@BSEG|FI|Accounting line item
BUZEI|Accounting line number|Sequence number of a posting within a financial document.|NUMC|001
HKONT|General ledger account|Account to which the journal entry line is posted.|CHAR|0000400100
SHKZG|Debit credit indicator|Shows which side of the account receives the posting.|CHAR|S
DMBTR|Amount in local currency|Value of the posting in company code currency.|CURR|110.00
WRBTR|Amount in document currency|Value of the posting in the transaction currency.|CURR|100.00
KOSTL|Cost center|Organizational unit responsible for the expense on the posting.|CHAR|CC120
PRCTR|Profit center|Management accounting unit used to analyze profitability.|CHAR|PC110
SGTXT|Line item text|Free text explaining an individual accounting posting.|CHAR|Packaging
AUGDT|Clearing date|Day the outstanding financial item was settled or cleared.|DATS|20250501
ZUONR|Assignment number|Reference used to group and sort accounting line items.|CHAR|APR-10
@KNA1|SD|General customer data
KUNNR|Customer number|Unique identifier of a customer master record.|CHAR|C2042
NAME1|Customer name|First name line of the customer organization.|CHAR|Example Works
LAND1|Customer country|Country key of the customer address.|CHAR|US
ORT01|Customer city|Town or city in the customer address.|CHAR|Exampleton
PSTLZ|Customer postal code|ZIP or postal code for the customer address.|CHAR|00000
REGIO|Customer region|State or province of the customer address.|CHAR|TX
STRAS|Customer street|Street and house number in the customer address.|CHAR|1 Example Lane
SPRAS|Customer language|Language key used for customer correspondence.|LANG|E
KTOKD|Customer account group|Classification controlling customer master maintenance and numbering.|CHAR|Z001
LOEVM|Central deletion flag|Indicates a customer marked for deletion across the client.|CHAR|X"""


TABLES = {
    line[1:].split("|")[0] for line in SOURCE.splitlines() if line.startswith("@")
}


def generate(path=PATH):
    with path.open("w", encoding="utf8", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(FIELDS)
        for line in SOURCE.splitlines():
            if line.startswith("@"):
                table, module, entity = line[1:].split("|")
            else:
                field, *details = line.split("|")
                writer.writerow([table, field, module, entity, *details])


if __name__ == "__main__":
    generate()
