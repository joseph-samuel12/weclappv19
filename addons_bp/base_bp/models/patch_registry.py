import logging

from odoo.orm.registry import Registry as OriginalRegistry

original_post_constraint = OriginalRegistry.post_constraint

CONSTRAINTS_TO_SKIP = {
        'res_partner_bank_unique_number',
    }

_logger = logging.getLogger(__name__)

def patched_post_constraint(self, cr, func, key):
    """
    Patched method to skip specific constraints.
    """
    if key in CONSTRAINTS_TO_SKIP:
        _logger.info(f"Constraint {key} skipped by custom Registry Successfully dropped !!!")
        return
    return original_post_constraint(self, cr, func, key)
    
OriginalRegistry.post_constraint = patched_post_constraint
