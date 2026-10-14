import unittest

from sdavl import validation


class PublishedSchemaChecks(unittest.TestCase):
    def test_declared_dialect_and_model_schema_match(self):
        schema = {'type': 'object', 'additionalProperties': False}
        published = {'$schema': 'https://json-schema.org/draft/2020-12/schema', **schema}
        self.assertTrue(validation.schema_matches(published, schema))

    def test_missing_or_wrong_dialect_is_not_silently_ignored(self):
        schema = {'type': 'object'}
        for dialect in (None, 'https://json-schema.org/draft-07/schema'):
            published = dict(schema)
            if dialect:
                published['$schema'] = dialect
            self.assertFalse(validation.schema_matches(published, schema))

    def test_changed_contract_cannot_pass(self):
        schema = {'type': 'object', 'additionalProperties': False}
        published = {'$schema': 'https://json-schema.org/draft/2020-12/schema',
                     **schema, 'additionalProperties': True}
        self.assertFalse(validation.schema_matches(published, schema))
