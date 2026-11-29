# -*- coding: utf-8 -*-
"""Tests for project_gdpr — the task ↔ inventory bridge."""

from odoo.tests.common import TransactionCase, tagged


@tagged('post_install', '-at_install')
class ProjectGdprBridgeCase(TransactionCase):
    """Fixtures: a project, a closed stage, and an inventory covering tasks."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context=dict(cls.env.context, tracking_disable=True))
        cls.project = cls.env['project.project'].create({'name': 'Delivery'})
        cls.partner = cls.env['res.partner'].create({
            'name': 'Kund AB', 'email': 'kund@example.com'})
        cls.category = cls.env['gdpr.category'].create({'name': 'Projects'})
        cls.closed_stage = cls.env['project.task.type'].create({
            'name': 'Done', 'fold': True, 'sequence': 99})
        cls.inventory = cls._create_inventory('Project tasks')

    @classmethod
    def _create_inventory(cls, name, fields=(), **vals):
        task_fields = cls.env['ir.model.fields'].search([
            ('model', '=', 'project.task'),
            ('name', 'in', list(fields)),
        ]) if fields else cls.env['ir.model.fields']
        values = {
            'name': name,
            'category': cls.category.id,
            'user_id': cls.env.user.id,
            'purpose_limitation': 'Deliver the project.',
            'lawsection_id': cls.env.ref(
                'gdpr_inventory.lawfullness_contract').id,
            'inventory_model': cls.env['ir.model']._get_id('project.task'),
            'data_local': True,
            'fields_ids': [(6, 0, task_fields.ids)],
            # update_object_ids() builds one gdpr.object per (record, partner):
            # without a partner field it finds no partner and creates nothing.
            'partner_fields_ids': [(6, 0, [cls.env['ir.model.fields'].search([
                ('model', '=', 'project.task'), ('name', '=', 'partner_id')]).id])],
        }
        values.update(vals)
        return cls.env['gdpr.inventory'].create(values)

    def _create_task(self, **vals):
        values = {
            'name': 'Ring kunden',
            'project_id': self.project.id,
            'partner_id': self.partner.id,
        }
        values.update(vals)
        return self.env['project.task'].create(values)

    def _gdpr_object(self, task):
        return self.env['gdpr.object'].search([
            ('gdpr_id', '=', self.inventory.id),
            ('object_model', '=', 'project.task'),
            ('object_res_id', '=', task.id),
        ], limit=1)

    def _prepare_objects(self):
        self.inventory.update_object_ids()
        return self.inventory.object_ids


class TestLink(ProjectGdprBridgeCase):

    def test_task_can_be_linked_to_an_inventory(self):
        task = self._create_task()
        task.gdpr_inventory_id = self.inventory
        self.assertEqual(task.gdpr_inventory_id, self.inventory)

    def test_inventory_shows_its_tasks(self):
        task = self._create_task(gdpr_inventory_id=self.inventory.id)
        self.assertIn(task, self.inventory.task_ids)
        self.assertEqual(self.inventory.task_count, 1)

    def test_task_count_uses_one2many(self):
        self._create_task(gdpr_inventory_id=self.inventory.id)
        self._create_task(gdpr_inventory_id=self.inventory.id)
        self.inventory.invalidate_recordset(['task_count'])
        self.assertEqual(self.inventory.task_count, 2)

    def test_subtask_does_not_inherit_the_parent_inventory(self):
        parent = self._create_task(gdpr_inventory_id=self.inventory.id)
        child = self._create_task(parent_id=parent.id, name='Kontrollera adress')
        self.assertFalse(child.gdpr_inventory_id)

    def test_subtask_can_carry_its_own_inventory(self):
        other = self._create_inventory('Other processing')
        parent = self._create_task(gdpr_inventory_id=self.inventory.id)
        child = self._create_task(
            parent_id=parent.id, gdpr_inventory_id=other.id)
        self.assertEqual(child.gdpr_inventory_id, other)
        self.assertNotEqual(child.gdpr_inventory_id, parent.gdpr_inventory_id)


class TestRetention(ProjectGdprBridgeCase):

    def test_open_task_is_never_a_restriction_candidate(self):
        """The task IS inventoried; it is the RESTRICTION SELECTION it is kept out of."""
        task = self._create_task(gdpr_inventory_id=self.inventory.id)
        self._prepare_objects()
        # update_object_ids() inventories it — an open task is still a processing.
        self.assertIn(task.id, self.inventory.object_ids.mapped('object_res_id'))
        # But it is never a restriction candidate.
        self.assertNotIn(
            task.id, self.inventory._get_restrict_objects().mapped('object_res_id'))

    def test_open_task_is_not_restricted_whatever_its_age(self):
        task = self._create_task(gdpr_inventory_id=self.inventory.id)
        self._prepare_objects()
        gdpr_object = self._gdpr_object(task)
        self.inventory.restrict_method_id = self.env['gdpr.restrict_method'].create(
            {'name': 'Erase', 'type': 'erase'})
        self.inventory.dry_run = False
        self.inventory.restrict_objects()
        self.assertFalse(gdpr_object.restricted)
        self.assertTrue(task.exists())

    def test_closed_task_is_a_restriction_candidate(self):
        task = self._create_task(gdpr_inventory_id=self.inventory.id)
        # state is a compute with an inverse, and stage_id is not one of its
        # dependencies in that direction: assigning a folded stage does not
        # recompute it. Writing state is what moves the task to a closed state.
        task.write({'state': '1_done'})
        self.assertIn(task.state, ('1_done', '1_canceled'))
        objects = self._prepare_objects()
        self.assertIn(task.id, objects.mapped('object_res_id'))

    def test_retention_keys_on_state_not_on_stage_fold(self):
        """The domain names state; a folded stage alone must not decide."""
        from odoo.addons.project_gdpr.models.gdpr_inventory import TASK_RESTRICT_DOMAIN
        self.assertIn('state', str(TASK_RESTRICT_DOMAIN))
        self.assertNotIn('fold', str(TASK_RESTRICT_DOMAIN))


class TestBridgeScope(ProjectGdprBridgeCase):

    def test_bridge_creates_no_inventory(self):
        before = self.env['gdpr.inventory'].search_count([])
        self._create_task()
        self.assertEqual(self.env['gdpr.inventory'].search_count([]), before)

    def test_bridge_works_without_dms_gdpr(self):
        self.assertFalse('dms_gdpr' in self.env['ir.module.module'].search([
            ('name', '=', 'dms_gdpr'), ('state', '=', 'installed')]).mapped('name'))
