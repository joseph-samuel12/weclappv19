# Part of bloopark systems.
# See LICENSE file for full copyright and licensing details.

from odoo import models


class PurchaseOrder(models.Model):
    _name = 'purchase.order'
    _inherit = ['purchase.order', 'weclapp.odoo.mixin']


class PurchaseOrderLine(models.Model):
    """This is needed because the external ID field can later be used to link purchase
    order line with its invoice line from weclapp."""

    _name = 'purchase.order.line'
    _inherit = ['purchase.order.line', 'weclapp.odoo.mixin']
