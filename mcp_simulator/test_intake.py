import asyncio
import base64
import io
import json
import os
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

from mcp_simulator.store import Store
from mcp_simulator.intake import Intake
from mcp_simulator.extract import extract
from mcp_simulator.handoff import receive


class IntakeTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name) / "state.sqlite3"
        self.env = patch.dict(os.environ, SOWADS_SIM_DB=str(self.path), SOWADS_SIM_CLIENT="demo-sowads")
        self.env.start()
        self.intake = Intake()

    def tearDown(self):
        self.env.stop()
        self.temp.cleanup()

    def file(self, name="brand.txt", text="Empresa: Empresa Exemplo\nProduto: Consultoria"):
        return self.intake.add_file(name, base64.b64encode(text.encode()).decode(), process=False)

    def test_immutable_package_retains_sources_and_user_provenance(self):
        self.intake.add_text("Empresa: Exemplo\nMarca: Horizonte\nPúblico: Pequenas empresas\nObjetivo: Gerar demanda")
        source = self.file()
        self.intake.process(source["id"])
        package = self.intake.generate(self.intake.state()["revision"])
        doc = self.intake.read_package()
        self.assertTrue(doc["fields"]["company"]["conflict"])
        self.assertEqual(doc["fields"]["brand"]["value"], "Horizonte")
        self.assertEqual(doc["fields"]["brand"]["status"], "extracted_unconfirmed")
        self.assertFalse(doc["policy"]["publication_authorized"])
        with zipfile.ZipFile(self.intake.package_path("zip")) as archive:
            self.assertEqual(archive.read(source["original"]), b"Empresa: Empresa Exemplo\nProduto: Consultoria")
            self.assertIn("brand-context.md", archive.namelist())
        self.assertEqual(self.intake.generate(self.intake.state()["revision"])["version"], package["version"])
        self.intake.save_fields({"brand": "Horizonte Confirmada"})
        with self.assertRaisesRegex(ValueError, "atualizado"):
            self.intake.read_package()
        self.assertEqual(self.intake.read_package(1)["fields"]["brand"]["value"], "Horizonte")
        self.intake.generate(self.intake.state()["revision"])
        self.assertEqual(self.intake.read_package()["fields"]["brand"]["status"], "user_declared")

    def test_processing_failures_manual_correction_and_scope(self):
        source = self.file("audio.wav", "invalid audio")
        with self.assertRaisesRegex(ValueError, "Aguarde"):
            self.intake.generate(self.intake.state()["revision"])
        self.intake.process(source["id"])
        self.assertEqual(self.intake.source(source["id"])["status"], "needs_input")
        self.intake.annotate(source["id"], "Marca: Horizonte")
        self.intake.generate(self.intake.state()["revision"])
        self.assertEqual(self.intake.read_package()["fields"]["brand"]["value"], "Horizonte")
        other = Intake(Store(client_id="demo-aurora"))
        with self.assertRaises(ValueError):
            other.source(source["id"])
        with self.assertRaises(ValueError):
            other.read_original(source["id"])
        self.assertEqual(other.state()["sources"], [])

    def test_upload_validation_duplicate_and_safe_filename(self):
        source = self.file("../../briefing.txt")
        self.assertEqual(source["name"], "briefing.txt")
        self.assertTrue(self.file()["duplicate"])
        self.assertEqual(len(self.intake.state()["sources"]), 1)
        with self.assertRaises(ValueError):
            self.intake.add_file("script.html", "YQ==")
        with self.assertRaises(ValueError):
            self.intake.add_file("briefing.pdf", "not-base64")
        with self.assertRaises(ValueError):
            self.intake.read_original(source["id"], -1)

    def test_real_mcp_receives_intake_not_fixture(self):
        self.intake.add_text("Empresa: Cliente Novo\nMarca: Horizonte\nObjetivo: Apresentar um produto")
        self.intake.generate(self.intake.state()["revision"])
        receipt = asyncio.run(receive())
        self.assertEqual(receipt["sources_received"], 1)
        self.assertGreater(receipt["text_characters_received"], 30)
        self.assertEqual(receipt["version"], 1)
        self.assertEqual(receipt["semantic_analysis"], "not_run")
        self.assertEqual(receipt["client_id"], "demo-sowads")

    def test_empty_or_stale_generation_and_missing_fields(self):
        with self.assertRaises(ValueError):
            self.intake.generate(0)
        self.intake.add_text("Uma referência livre, sem rótulos estruturados.")
        with self.assertRaises(ValueError):
            self.intake.generate(0)
        self.intake.generate(1)
        self.assertIn("Empresa", self.intake.read_package()["missing_information"])
        self.assertIn("Uma referência livre", self.intake.markdown(self.intake.read_package()))

    def test_office_shared_strings_are_resolved(self):
        path = Path(self.temp.name) / "catalog.xlsx"
        with zipfile.ZipFile(path, "w") as z:
            z.writestr("xl/sharedStrings.xml", '<sst><si><t>Marca: Horizonte</t></si></sst>')
            z.writestr("xl/worksheets/sheet1.xml", '<worksheet><sheetData><row><c t="s"><v>0</v></c></row></sheetData></worksheet>')
        result = extract(path)
        self.assertIn("Marca: Horizonte", result["text"])
        self.assertNotEqual(result["text"].strip(), "0")

    def test_word_preserves_paragraph_boundaries(self):
        path = Path(self.temp.name) / "company.docx"
        with zipfile.ZipFile(path, "w") as z:
            z.writestr("word/document.xml", '<document><body><p><r><t>Empresa: Horizonte</t></r></p><p><r><t>Objetivo: Gerar demanda</t></r></p></body></document>')
        self.assertEqual(extract(path)["text"], "Empresa: Horizonte\nObjetivo: Gerar demanda")


if __name__ == "__main__":
    unittest.main()
