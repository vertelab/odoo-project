# -*- coding: utf-8 -*-
"""Task ↔ GDPR inventory linkage.

A task is where work about a person is described in the most detail, but
nothing connected it to the processing activity that justifies it. This module
adds that link.

Two decisions shape the code:

* The link is per task. A sub-task is not assumed to be covered by its parent —
  it can describe another person than the parent does. A sub-task without its
  own inventory is reported to the officer instead of being inherited.
* Whether a task's free text is personal data is decided on the inventory (by
  listing ``description`` among its fields), not here. The bridge reports when
  the inventory has not decided.

Retention is decided by ``state``, not by ``stage_id.fold``: ``state`` is
stored, indexed and limited to a closed set of values, while ``fold`` is a
kanban preference on ``project.task.type``. The bridge reads ``state`` and
never writes it.
"""

from odoo import api, fields, models


class ProjectTask(models.Model):
    _inherit = 'project.task'

    gdpr_inventory_id = fields.Many2one(
        comodel_name='gdpr.inventory',
        string='GDPR Inventory',
        index=True,
        tracking=True,
        ondelete='restrict',
        groups='gdpr_inventory.group_gdpr_user',
        help="The processing activity under which this task's personal data is "
             "processed. Not inherited by sub-tasks: a sub-task can describe "
             "another person than its parent does.",
    )
    gdpr_holds_personal_data = fields.Boolean(
        string='Holds Personal Data',
        compute='_compute_gdpr_holds_personal_data',
        search='_search_gdpr_holds_personal_data',
        help="True when the task links a partner or carries a description. "
             "Whether that text is personal data is decided by the inventory.",
    )

    @api.depends('partner_id', 'description')
    def _compute_gdpr_holds_personal_data(self):
        for task in self:
            task.gdpr_holds_personal_data = bool(
                task.partner_id or task.description)

    def _search_gdpr_holds_personal_data(self, operator, value):
        if operator not in ('=', '!=') or not isinstance(value, bool):
            raise NotImplementedError(
                "The search does not support operator %(operator)s or value "
                "%(value)s." % {'operator': operator, 'value': value})
        if (operator == '=') == bool(value):
            return ['|', ('partner_id', '!=', False), ('description', '!=', False)]
        return ['&', ('partner_id', '=', False), ('description', '=', False)]

    @api.model
    def _gdpr_judged_task_domain(self):
        """The tasks this module judges.

        Archived tasks are out of scope, and so are recurring tasks: a
        recurring task is the template for a series, and erasing it would stop
        the series rather than let a single occurrence expire.
        """
        return [('active', '=', True), ('recurring_task', '=', False)]

    @api.model
    def _gdpr_uncovered_domain(self):
        """Tasks that hold personal data but no inventory covers."""
        return ['&'] + self._gdpr_judged_task_domain() + [
            ('gdpr_holds_personal_data', '=', True),
            ('gdpr_inventory_id', '=', False),
        ]

    @api.model
    def _gdpr_uncovered_subtask_domain(self):
        """Sub-tasks without an inventory of their own.

        Reported even when the parent is covered, and even when the sub-task
        carries neither a partner nor a description: the person may be named in
        the title alone ("Check Anna's sister's address").
        """
        return ['&'] + self._gdpr_judged_task_domain() + [
            ('parent_id', '!=', False),
            ('gdpr_inventory_id', '=', False),
        ]

    @api.model
    def _gdpr_unclassified_freetext_domain(self):
        """Covered tasks whose inventory does not classify the free text."""
        description_field = self.env['ir.model.fields']._get(
            'project.task', 'description')
        return ['&'] + self._gdpr_judged_task_domain() + [
            ('gdpr_inventory_id', '!=', False),
            ('description', '!=', False),
            ('gdpr_inventory_id.fields_ids', 'not in', description_field.ids),
        ]

    @api.model
    def _gdpr_uncovered_tasks(self):
        return self.search(self._gdpr_uncovered_domain())

    @api.model
    def _gdpr_uncovered_subtasks(self):
        return self.search(self._gdpr_uncovered_subtask_domain())

    @api.model
    def _gdpr_unclassified_freetext_tasks(self):
        return self.search(self._gdpr_unclassified_freetext_domain())

    @api.model
    def _gdpr_task_action(self, domain, name):
        return {
            'type': 'ir.actions.act_window',
            'name': name,
            'res_model': 'project.task',
            'view_mode': 'list,form',
            'domain': domain,
            'context': {'create': False},
        }

    @api.model
    def _gdpr_uncovered_action(self):
        return self._gdpr_task_action(
            self._gdpr_uncovered_domain(),
            'Tasks without a covering inventory')

    @api.model
    def _gdpr_uncovered_subtask_action(self):
        return self._gdpr_task_action(
            self._gdpr_uncovered_subtask_domain(),
            'Sub-tasks without their own inventory')

    @api.model
    def _gdpr_unclassified_freetext_action(self):
        return self._gdpr_task_action(
            self._gdpr_unclassified_freetext_domain(),
            'Tasks with unclassified free text')
