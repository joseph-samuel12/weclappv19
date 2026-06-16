# Part of bloopark systems.
# See LICENSE file for full copyright and licensing details.

from odoo import models


class ProductPricelistItem(models.Model):
    _name = "product.pricelist.item"
    _inherit = ['product.pricelist.item', 'weclapp.odoo.mixin']
