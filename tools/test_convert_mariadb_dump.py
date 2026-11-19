from pathlib import Path
import tempfile
import unittest

from tools.convert_mariadb_dump import convert


class ConversionTests(unittest.TestCase):
    def run_conversion(self, content):
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / 'source.sql'
            output = Path(folder) / 'output.sql'
            source.write_bytes(content)
            counts = convert(source, output)
            self.assertEqual(source.read_bytes(), content)
            return output.read_bytes(), counts

    def test_uuid_schema_and_only_uuid_values_change(self):
        source = (
            b'/*M!999999\\- enable the sandbox mode */\n'
            b'CREATE TABLE `ebooks_ebook` (\n'
            b'  `id` uuid NOT NULL,\n'
            b'  `title` varchar(200) NOT NULL\n'
            b') ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_uca1400_ai_ci;\n'
            b"INSERT INTO `ebooks_ebook` (`id`, `title`) VALUES ('12345678-1234-5678-9abc-123456789abc','a,b \\' quoted, utf8mb4_uca1400_ai_ci');\n"
        )
        result, counts = self.run_conversion(source)
        self.assertIn(b'`id` char(32) NOT NULL', result)
        self.assertIn(b"VALUES ('12345678123456789abc123456789abc','a,b \\' quoted, utf8mb4_uca1400_ai_ci')", result)
        self.assertIn(b'COLLATE=utf8mb4_unicode_520_ci;', result)
        self.assertNotIn(b'sandbox', result)
        self.assertEqual(counts['uuid_values'], 1)

    def test_base64_default_and_row_contents_are_preserved(self):
        row = b"INSERT INTO `music` (`id`, `img`) VALUES (1,'data:image/jpeg;base64,/9j/ABC==');\n"
        source = (
            b'CREATE TABLE `music` (\n'
            b"  `img` longtext DEFAULT 'data:image/jpeg;base64,/9j/ABC==',\n"
            b"  `other` text DEFAULT (''),\n"
            b"  `name` varchar(255) DEFAULT ''\n"
            b') ENGINE=InnoDB COLLATE=utf8mb4_uca1400_ai_ci;\n' + row
        )
        result, counts = self.run_conversion(source)
        self.assertIn(b"`img` longtext DEFAULT ('data:image/jpeg;base64,/9j/ABC==')", result)
        self.assertIn(b"`other` text DEFAULT ('')", result)
        self.assertIn(b"`name` varchar(255) DEFAULT ''", result)
        self.assertTrue(result.endswith(row))
        self.assertEqual(counts['text_defaults'], 1)

    def test_uuid_column_can_be_after_other_columns(self):
        result, _ = self.run_conversion(
            b'CREATE TABLE `example` (\n `id` uuid NOT NULL\n);\n'
            b"INSERT INTO `example` (`name`,`id`) VALUES ('it''s, valid','12345678-1234-5678-9abc-123456789abc');\n"
        )
        self.assertIn(b"'it''s, valid','12345678123456789abc123456789abc'", result)

    def test_existing_output_is_not_overwritten(self):
        with tempfile.TemporaryDirectory() as folder:
            source, output = Path(folder) / 'a.sql', Path(folder) / 'b.sql'
            source.write_bytes(b'-- test\n')
            output.write_bytes(b'keep')
            with self.assertRaises(FileExistsError):
                convert(source, output)
            self.assertEqual(output.read_bytes(), b'keep')

    def test_incompatible_export_flags_fail_explicitly(self):
        with self.assertRaisesRegex(ValueError, 'complete-insert'):
            self.run_conversion(b"INSERT INTO `music` VALUES (1,'example');\n")
        with self.assertRaisesRegex(ValueError, 'skip-extended-insert'):
            self.run_conversion(
                b'CREATE TABLE `t` (\n `id` uuid NOT NULL\n);\n'
                b"INSERT INTO `t` (`id`) VALUES ('12345678-1234-5678-9abc-123456789abc'),('12345678-1234-5678-9abc-123456789abc');\n"
            )


if __name__ == '__main__':
    unittest.main()
