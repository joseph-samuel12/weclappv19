# Part of bloopark systems.
# See LICENSE file for full copyright and licensing details.

from odoo import models


class SaleOrder(models.Model):
    _name = 'sale.order'
    _inherit = ['sale.order', 'weclapp.odoo.mixin']


class SaleOrderLine(models.Model):
    """This is needed because the external ID field can later be used to link sale order
    line with its invoice line from weclapp."""

    _name = 'sale.order.line'
    _inherit = ['sale.order.line', 'weclapp.odoo.mixin']
