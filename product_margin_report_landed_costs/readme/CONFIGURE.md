Odoo only applies landed costs to products whose category uses the
First In First Out (FIFO) or Average Cost (AVCO) costing method. Set one of
them in the Costing Method field of the category (Inventory > Configuration >
Products > Product Categories) of the products whose landed costs must appear
in the report.

The report only counts landed costs in the Posted state. Draft and cancelled
landed costs are left out.

The module does not depend on the accounting standard: the report reads the
landed costs from the validated landed cost records, so it gives the same
figures with Anglo-Saxon and with Continental accounting, and with manual or
automated inventory valuation.
