import importlib.util
import os
import unittest

_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts", "validate.py")
_spec = importlib.util.spec_from_file_location("validate", _path)
validate = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(validate)


def errors_for(tasks=None, triggers=None, inputs=None):
    doc = {
        "name": "Test Template",
        "definition": {
            "version": "v1",
            "inputs": inputs or [],
            "triggers": triggers if triggers is not None else [{"type": "manual"}],
            "tasks": tasks or [{"id": "say_hi", "type": "core.print", "params": {"message": "hi"}}],
        },
    }
    return validate.validate_workflow_semantics(doc, "templates/test.yaml")


class InputDefaults(unittest.TestCase):
    def test_example_dot_com_default_is_rejected(self):
        self.assertEqual(
            ["input 'domains': default ['example.com'] is a placeholder; leave it empty and mark the input required"],
            errors_for(inputs=[{"id": "domains", "type": "array", "default": ["example.com"]}]),
        )

    def test_fixed_region_default_is_rejected(self):
        self.assertEqual(
            ["input 'aws_region': default region 'us-east-1' silently limits every run to it; make the input required"],
            errors_for(inputs=[{"id": "aws_region", "type": "string", "default": "us-east-1"}]),
        )

    def test_region_without_default_must_be_required(self):
        expected = ["input 'aws_region': region input must be required: true so the form asks for it"]
        self.assertEqual(expected, errors_for(inputs=[{"id": "aws_region", "type": "string", "required": False}]))
        self.assertEqual(expected, errors_for(inputs=[{"id": "aws_region", "type": "string"}]))

    def test_real_defaults_pass(self):
        inputs = [
            {"id": "aws_region", "type": "string", "required": True},
            {"id": "base_url", "type": "string", "default": "https://api.pagerduty.com"},
            {"id": "tcp_port", "type": "string", "default": "443"},
        ]
        self.assertEqual([], errors_for(inputs=inputs))


class ChangeSteps(unittest.TestCase):
    ROLLBACK = {"id": "rollback", "type": "k8s.rollout_undo",
                "params": {"namespace": "{{ Inputs.namespace }}", "name": "{{ Inputs.name }}", "from_revision": "{{ Inputs.from_revision }}"}}

    def test_rollback_started_by_an_event_needs_an_approval(self):
        self.assertEqual(
            ["task 'rollback' changes a live workload and the template can start without a person (event); add a core.approval before it"],
            errors_for(tasks=[self.ROLLBACK], triggers=[{"type": "event"}]),
        )

    def test_rollback_started_by_a_person_passes(self):
        self.assertEqual([], errors_for(tasks=[self.ROLLBACK]))


class BeeYaml(unittest.TestCase):
    def test_unquoted_colon_in_eval_name_is_rejected(self):
        import tempfile
        with tempfile.TemporaryDirectory() as root:
            d = os.path.join(root, "bees", "demo", "evals")
            os.makedirs(d)
            with open(os.path.join(d, "ok.yaml"), "w") as f:
                f.write("name: 'answers {\"max\": 1}'\ntrigger: fixtures/run.json\n")
            os.makedirs(os.path.join(root, "bees", "demo", ".bee"))
            with open(os.path.join(root, "bees", "demo", ".bee", "bee.yaml"), "w") as f:
                f.write("description: a: b\n")
            with open(os.path.join(d, "bad.yaml"), "w") as f:
                f.write('name: answers {"max": 1} and more\ntrigger: fixtures/run.json\n')
            got = validate.bee_yaml_errors(root)
            self.assertEqual(["bee.yaml", "bad.yaml"], [os.path.basename(p) for p, _ in got])


if __name__ == "__main__":
    unittest.main()

