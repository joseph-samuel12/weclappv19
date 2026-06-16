# Part of bloopark systems.
# See LICENSE file for full copyright and licensing details.
import json
import logging
from urllib.parse import urljoin

import requests
from odoo import Command, fields, models

_logger = logging.getLogger(__name__)


class ResPartner(models.Model):
    _name = 'res.partner'
    _inherit = ['res.partner', 'weclapp.odoo.mixin', 'weclapp.connector.mixin']

    external_parent_id = fields.Integer('External Parent ID')
    external_contacts = fields.Char(
        help='Technical field to store the external IDs of related contacts '
        'as a comma-separated values string.'
    )
    external_delivery_address = fields.Boolean()
    external_invoice_address = fields.Boolean()
    external_prime_address = fields.Boolean()
    address_no_name = fields.Boolean(
        help='Technical field use for addresses without name.'
    )
    external_address = fields.Boolean(
        help='Technical field to specify that this partner is an address.'
    )
    external_address_processed = fields.Boolean(
        help='Technical field to specify that this address was processed. '
        'In case the post-create process fails, we can continue from here '
        'and avoid creating duplicate addresses.'
    )
    external_job_position_id = fields.Char()
    external_party_email_addresses = fields.Text()
    external_invoice_email_id = fields.Char()
    external_sale_invoice_email_id = fields.Char()
    external_shipping_email_id = fields.Char()
    external_sale_order_email_id = fields.Char()
    external_quotation_email_id = fields.Char()

    def post_create_process(self):
        self._assign_contacts_parent()
        self._assign_company_contacts()
        self._update_addresses()
        self._update_bank_accounts()
        self._update_related_contacts()
        self._update_party_address()
        self._update_job_position()
        self._merge_addresses()

    def _assign_contacts_parent(self):
        """Link child contacts to their parents using `parentPartyId`."""
        _logger.info('..... Assigning Parents.')
        query = """
            UPDATE res_partner AS p
            SET parent_id = (
                SELECT parent.id
                FROM res_partner AS parent
                WHERE parent.external_id = p.external_parent_id
                LIMIT 1
            )
            WHERE p.external_parent_id > 0;
        """
        self.env.cr.execute(query)
        self.env.cr.commit()

    def _assign_company_contacts(self):
        """Assign contacts to companies.

        In Weclapp, a single contact can be linked to a Company in two ways:
        - He has the Company as Parent Contact.
        - He is a Contact of the Company.

        But, in Odoo, one Contact can have only one parent and we have to
        deal with this situation in a different way. This  solution is based on
        assuming relation between contacts by parent_id using partyParentId;
        and creating a new field `external_contacts` to store other relations
        """
        _logger.info('..... Assigning Contacts.')
        partners = self.search(
            [
                ('external_id', '!=', False),
                ('external_contacts', '!=', ""),
            ]
        )
        if partners:
            external_ids = partners.mapped('external_contacts')
            result_list = list(map(int, ','.join(external_ids).split(',')))
            mapping = {
                str(partner.external_id): partner.id
                for partner in self.search([('external_id', 'in', result_list)])
            }
            total = len(partners)
            for index, partner in enumerate(partners, start=1):
                _logger.info(f'..... Assigning Contact {index}/{total}')
                for contact in partner.external_contacts.split(','):
                    if contact in mapping:
                        partner.write({'contact_ids': [Command.link(mapping[contact])]})
                    else:
                        _logger.warning(f'##### Contact {contact} not found.')

    def _merge_addresses(self):
        """Merge invoice addresses and delivery addresses if they are only two and one
        of them has an email and the other doesn't have an email but has a name."""
        records = self.search([('external_id', '!=', False), ('parent_id', '=', False)])
        records_to_delete = self.env["res.partner"]
        total = len(records)
        for index, rec in enumerate(records, start=1):
            _logger.info(f'..... Merging Addresses {index}/{total}')
            if len(rec.child_ids) > 0:
                deliveries = rec.child_ids.filtered(
                    lambda child: child.type == 'delivery'
                )
                if len(deliveries) > 2:
                    delivery_wo_email = deliveries.filtered(
                        lambda child: not child.email
                    )
                    delivery_w_email = deliveries.filtered(
                        lambda child: child.email and not child.name
                    )
                    if delivery_wo_email and delivery_w_email:
                        delivery_wo_email.write({"email": delivery_w_email[0].email})
                invoices = rec.child_ids.filtered(lambda child: child.type == 'invoice')
                if len(invoices) > 2:
                    invoice_wo_email = invoices.filtered(lambda child: not child.email)
                    invoice_w_email = invoices.filtered(
                        lambda child: child.email and not child.name
                    )
                    if invoice_wo_email and invoice_w_email:
                        invoice_wo_email.write({"email": invoice_w_email[0].email})
            deliveries = rec.child_ids.filtered(lambda child: child.type == 'delivery')
            invoices = rec.child_ids.filtered(lambda child: child.type == 'invoice')
            delivery_w_email = deliveries.filtered(
                lambda child: child.email and not child.name
            )
            delivery_keep = deliveries.filtered(
                lambda child: child.email and child.name
            )
            invoice_w_email = invoices.filtered(
                lambda child: child.email and not child.name
            )
            invoice_keep = invoices.filtered(lambda child: child.email and child.name)
            if len(delivery_w_email) > 0 and len(delivery_keep) > 0:
                records_to_delete += delivery_w_email
            if len(invoice_w_email) > 0 and len(invoice_keep) > 0:
                records_to_delete += invoice_w_email
        records_to_delete.unlink()

    def _update_addresses(self):
        """Update Contact Addresses.

        Addresses were created during the import process. Aux fields
        were set to specify if the address is delivery, invoice or
        prime. Also, the name of the address was set from the name, of
        an aux name was set and a boolean field was set to indicate that
        the address has no name.
        """
        _logger.info('..... Fixing Contact Addresses.')
        _logger.info('..... Deleting primary addresses.')
        addresses = self.search(
            [
                ('external_address', '=', True),
                ('external_address_processed', '=', False),
                ('external_prime_address', '=', True),
                ('external_delivery_address', '=', False),
                ('external_invoice_address', '=', False),
            ]
        )
        # if the created addresses where only prime_address, we can delete them
        # as we extracted the information and set already to parent contact.
        addresses.unlink()
        self.env.cr.commit()

        _logger.info('..... Fixing Delivery and Invoice addresses.')
        addresses = self.search(
            [
                ('external_address', '=', True),
                ('external_address_processed', '=', False),
            ]
        )
        total = len(addresses)
        for index, address in enumerate(addresses, start=1):
            _logger.info(f'..... Fixing Address {index}/{total}')
            # update address name if name was not set, to be its parent name
            if address.address_no_name:
                address.name = address.parent_id.name
            # update address type
            delivery = address.external_delivery_address
            invoice = address.external_invoice_address
            # check other cases
            if delivery and invoice:
                address.type = 'delivery'
                address.copy(
                    default={
                        "type": "invoice",
                        "name": address.name,
                        "external_address_processed": True,
                    }
                )
            elif delivery:
                address.type = 'delivery'
            elif invoice:
                address.type = 'invoice'
        addresses.write({'external_address_processed': True})

    def _update_bank_accounts(self):
        """Update Partner Bank Accounts."""
        bank_accounts = self.env['res.partner.bank'].search(
            [
                ('external_id', '!=', False),
            ]
        )
        found_bank_name = {}
        total = len(bank_accounts)
        for index, bank_account in enumerate(bank_accounts, start=1):
            _logger.info(f'..... Updating Bank Account {index}/{total}')
            if bank_account.external_bank_name_missing:
                _logger.info('################## Bank Name Missing.')
            else:
                name = bank_account.external_bank_name
                bank_id = found_bank_name.get(name, False)
                if not bank_id:
                    bank_id = (
                        self.env['res.bank']
                        .create(
                            {
                                'name': name,
                                'bic': bank_account.external_bank_bic,
                            }
                        )
                        .id
                    )
                    found_bank_name[name] = bank_id
                bank_account.bank_id = bank_id

    def _update_related_contacts(self):
        _logger.info('..... Updating Related Contacts.')
        partners = self.search([('related_to_ids', '!=', False)])
        total = len(partners)
        for index, partner in enumerate(partners, start=1):
            _logger.info(f'..... Updating Related Contact {index}/{total}')
            if len(partner.related_to_ids) == 1:
                try:
                    partner._convert_related_contact_to_child(
                        parent_id=partner.related_to_ids
                    )
                except Exception as e:
                    _logger.warning(
                        "########### Skipping processing parent for %s: %s"
                        % (partner.name, str(e))
                    )

    def _update_job_position(self):
        """Update the Job Position into contact."""
        _logger.info('..... Updating Job Positions')

        partners = self.search([('external_job_position_id', '!=', False)])
        if partners:
            partners_count = len(partners)
            tenant_url, headers = self._get_credentials()
            resource_url = urljoin(tenant_url + "/", 'personRole/')
            response = requests.get(resource_url, headers=headers)
            jobs = response.json()["result"]
            if response.status_code == 200 and "result" in response.json():
                for index, rec in enumerate(partners, start=1):
                    _logger.info(
                        f'..... Updating Job Position {index}/{partners_count}'
                    )
                    for item in jobs:
                        if item.get('id') == rec.external_job_position_id:
                            rec.function = item.get('name')

    def _update_party_address(self):
        """Update the email addresses in contact."""
        _logger.info('..... Updating Party Addresses')
        partners_with_party_email_address = self.search(
            [
                ('parent_id', '=', False),
                '|',
                '|',
                '|',
                '|',
                ('external_invoice_email_id', '!=', ''),
                ('external_sale_invoice_email_id', '!=', ''),
                ('external_shipping_email_id', '!=', ''),
                ('external_sale_order_email_id', '!=', ''),
                ('external_quotation_email_id', '!=', ''),
            ]
        )
        email_mapping = {}
        if partners_with_party_email_address:
            partner_with_addresses_count = len(partners_with_party_email_address)
            for partner in partners_with_party_email_address:
                addresses = partner.external_party_email_addresses.replace("\'", "\"")
                addresses = json.loads(addresses)
                for address in addresses:
                    email_id = address.get('id')
                    email = address.get('toAddresses')
                    if email_id not in email_mapping:
                        email_mapping[email_id] = email

            for index, partner in enumerate(partners_with_party_email_address, start=1):
                _logger.info(
                    f'..... Fixing email address {index}/{partner_with_addresses_count}'
                )
                self._set_email_address(partner, email_mapping)

    def _set_email_address(self, partner, email_mapping):
        create_values = []
        if email_mapping.get(partner.external_invoice_email_id):
            create_values.append(
                {
                    'type': 'invoice',
                    'email': email_mapping.get(partner.external_invoice_email_id),
                }
            )
        if email_mapping.get(partner.external_sale_invoice_email_id):
            create_values.append(
                {
                    'type': 'invoice',
                    'email': email_mapping.get(partner.external_sale_invoice_email_id),
                }
            )
        if email_mapping.get(partner.external_shipping_email_id):
            create_values.append(
                {
                    'type': 'delivery',
                    'email': email_mapping.get(partner.external_shipping_email_id),
                }
            )
        if email_mapping.get(partner.external_sale_order_email_id):
            create_values.append(
                {
                    'name': 'Sales',
                    'type': 'contact',
                    'email': email_mapping.get(partner.external_sale_order_email_id),
                }
            )
        if email_mapping.get(partner.external_quotation_email_id):
            create_values.append(
                {
                    'name': 'Quotataion',
                    'type': 'contact',
                    'email': email_mapping.get(partner.external_quotation_email_id),
                }
            )
        if create_values:
            partner._create_contacts_from_email(create_values)

    def _create_contacts_from_email(self, create_values):
        if create_values:
            contacts_to_link = self.create(create_values)
            self.child_ids = [
                (4, contact_to_link.id, 0) for contact_to_link in contacts_to_link
            ]
