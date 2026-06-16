# Part of bloopark systems.
# See LICENSE file for full copyright and licensing details.

import base64
import logging

from odoo import Command, fields, models

_logger = logging.getLogger(__name__)


class IrAttachment(models.Model):
    _name = 'ir.attachment'
    _inherit = ['ir.attachment', 'weclapp.odoo.mixin', 'weclapp.connector.mixin']

    external_reference = fields.Char(
        help='Technical field to store the document reference. '
        'Something like comment.4861.4862 to use it later to download the '
        'content from Weclapp. This means the document was linked to the '
        'entityName `comment` with entityId 4861 and the documentId 4862.'
    )
    processed = fields.Boolean(
        help='Technical field to mark the attachment as processed on '
        'the Post Create process. Needed because attachments are created '
        'on different steps.'
    )

    def post_create_process(self):
        """Download attachments content.

        There is no other way in Weclapp, rather than calling and endpoint
        to download the files providing the entityId and entityName.

        Check also the special case of attachment from mail.message. For this
        case, the model and res id have to be changed to the record that
        contains the message and the attachment has to be assigned to
        `attachment_ids` field on the message record; in order to show the
        attachment in the chatter linked to the message.

        Mark the attachments as processed after downloading the content,
        to avoid downloading them again on next call of Documents resource.
        """
        attachments = self.search(
            [
                ('external_id', '!=', False),
                ('processed', '=', False),
            ]
        )
        total = len(attachments)
        for index, attachment in enumerate(attachments, start=1):
            _logger.info(f'...... Downloading attachment {index}/{total}')
            attachment.download_content()
            # check chatter attachments
            if 'comment' in attachment.external_reference:
                attachment.process_chatter_attachment()

    def download_content(self):
        self.ensure_one()
        # TODO: use external reference to compute res_model and res_id,
        # and remove them from the custom methods in the mapping (
        # check if this is faster or not)
        content = self.download_document_content(self.external_reference)
        self.write(
            {
                'datas': base64.b64encode(content).decode('utf-8'),
                'processed': True,
            }
        )

    def process_chatter_attachment(self):
        """Process this attachment if it belongs to a chatter message.

        Change model to `helpdesk.ticket` and assign new res_id
        """
        self.ensure_one()
        if not self.external_reference:
            return

        entity_name, entity_id, external_id = self.external_reference.split('.')
        if not entity_name == 'comment':
            return

        message = self.env['mail.message'].search(
            [
                ('external_id', '=', entity_id),
            ]
        )
        if message.external_id == int(entity_id):
            message.write(
                {
                    'attachment_ids': [Command.link(self.id)],
                }
            )
            # TODO what about attachment in other models?
            # do we only have messages in Helpdesk tickets?
            self.write(
                {
                    'res_model': 'helpdesk.ticket',
                    'res_id': message.res_id,
                }
            )
