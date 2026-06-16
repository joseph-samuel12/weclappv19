# Part of bloopark systems.
# See LICENSE file for full copyright and licensing details.
import base64
import logging
from datetime import datetime
from urllib.parse import urljoin

import requests
from dateutil.relativedelta import relativedelta
from odoo import models

_logger = logging.getLogger(__name__)


class ProductProduct(models.Model):
    _name = "product.product"
    _inherit = ['product.product', 'weclapp.odoo.mixin', 'weclapp.connector.mixin']

    def post_create_process(self):
        """Update image & prices of the product after it's been created."""
        self._process_purchase_prices()
        self._update_main_image()
        self.update_uom_po()

    def update_uom_po(self):
        products = self.env["product.template"].search(
            [("uom_id.external_id", "!=", False)]
        )
        for product in products.filtered(lambda p: p.uom_id.id != p.uom_po_id.id):
            product.uom_po_id = product.uom_id.id

    def get_weclapp_purchase_prices(self):
        """Get all purchase prices from weclapp of all products."""
        tenant_url, headers = self._get_credentials()
        page = 1
        page_size = 1000
        fetch_again = True
        res = []
        while fetch_again:
            url = f"articleSupplySource?page={page}&pageSize={page_size}&sort=articleNumber"
            resource_url = urljoin(tenant_url + "/", url)
            response = requests.get(resource_url, headers=headers)
            if response.status_code == 200 and "result" in response.json():
                res += response.json()["result"]
                page += 1
                if len(response.json()["result"]) < page_size:
                    fetch_again = False
            else:
                fetch_again = False
        return res

    def _process_purchase_prices(self):
        """process all prices according to the given criteria.

        Based on Supply Sources tab from articles in weclapp,
        map the same to purchase tab in Odoo product level Suppliers = Vendor Name
        Price = Purchase Price
        Supplier Article Number = Vendor Product Code
        """
        with self.pool.cursor() as new_cr:
            try:
                this = self.with_env(self.env(cr=new_cr))
                res = this.get_weclapp_purchase_prices()
                article_numbers = list(
                    set(map(lambda item: item["articleNumber"], res))
                )
                products = this.search(
                    [('external_id', '!=', False), ('default_code', '!=', False)]
                )
                products_dict = {product.default_code: product for product in products}
                for article_number in article_numbers:
                    product = products_dict.get(article_number, False)
                    # If there's no product we move on
                    if not product:
                        continue
                    # Get all supply sources for the product
                    product_prices = list(
                        filter(
                            lambda item: item['articleNumber'] == product.default_code,
                            res,
                        )
                    )
                    # Loop through supply sources of product
                    for product_pricing in product_prices:
                        supplier_id = this.env["res.partner"].search(
                            [("external_id", "=", product_pricing["supplierId"])],
                            limit=1,
                        )
                        # Supplier is required, we move on if not found
                        if not supplier_id:
                            continue
                        # These are main vals that don't change with each price
                        vals = {
                            "partner_id": supplier_id.id,
                            "product_id": product.id,
                            "product_tmpl_id": product.product_tmpl_id.id,
                        }
                        for price in product_pricing["articlePrices"]:
                            vals.update(
                                {
                                    "price": float(price["price"]),
                                    "sequence": str(price["positionNumber"]),
                                    "min_qty": float(price.get("priceScaleValue", 0)),
                                    "date_end": self._format_date_from_json_int(
                                        price.get("endDate", False)
                                    ),
                                    "date_start": self._format_date_from_json_int(
                                        price.get("startDate", False)
                                    ),
                                }
                            )
                            _logger.info(vals)
                            this.env["product.supplierinfo"].create(vals)
            except Exception as e:
                _logger.error(f"#### Error on Price Process Thread: {e}")
                new_cr.rollback()

    def _update_main_image(self):
        """Get image from weclapp image download URL, the artikel endpoint does not
        return a URL neither does it return base64, that is why we need to create
        another http call."""
        # FIXME: We should filter this better
        products = self.search([("external_id", "!=", False)])
        for product in products:
            tenant_url, headers = self._get_credentials()
            url = f"article/id/{product.external_id}/downloadMainArticleImage"
            resource_url = urljoin(tenant_url + "/", url)
            response = requests.get(resource_url, headers=headers)
            if response.status_code == 200:
                image_1920 = base64.b64encode(response.content)
                product.image_1920 = image_1920

    def _format_date_from_json_int(self, date_number):
        """Convert from JSON number to Datetime.

        The input is assumed to be a JSON number (integer) representing
        the number of milliseconds since 1970-01-01T00:00:00Z, and the function
        converts this number to a datetime object.

        Args:
            date_number (int): Serialized as the milliseconds since
            1970-01-01T00:00:00Z (as a JSON number)
        Returns:
            str representation of the datetime object
        """
        if not date_number:
            return False
        seconds = date_number / 1000
        dt = datetime.fromtimestamp(seconds)
        # Sometimes we get an incorrect date like 0021-03-07,
        #  and we convert that to 2021-03-07 because odoo
        #  raises and error if the date is less than 1000-01-01
        if dt.year < 100:
            dt = dt + relativedelta(years=2000)
        return dt.strftime("%Y-%m-%d %H:%M:%S")
