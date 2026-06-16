# Part of bloopark systems.
# See LICENSE file for full copyright and licensing details.

from odoo import fields, models


class ProductCategory(models.Model):
    _name = "product.category"
    _inherit = ['product.category', 'weclapp.odoo.mixin']

    external_parent_id = fields.Integer('External Parent ID')

    def post_create_process(self):
        self._assign_category_parent()

    def _assign_category_parent(self):
        """Link child contacts to their parents using `parentPartyId`."""
        query = """
            UPDATE product_category AS p
            SET parent_id = (
                SELECT parent.id
                FROM product_category AS parent
                WHERE parent.external_id = p.external_parent_id
                LIMIT 1
            )
            WHERE p.external_parent_id > 0;
        """
        self.env.cr.execute(query)
        self.env.cr.commit()
