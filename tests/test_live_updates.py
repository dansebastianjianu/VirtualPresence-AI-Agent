"""New answers and profile files must reach the next message without a restart."""
import os
import sys
import tempfile
import unittest
from pathlib import Path

from pypdf import PdfWriter

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import qa_store
import VirtuDan


class LiveUpdates(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        qa_store.DB_PATH = self.folder / "qa.db"
        VirtuDan.PROFILE_PDF = str(self.folder / "profile.pdf")
        VirtuDan.PROFILE_SUMMARY = str(self.folder / "summary.txt")
        VirtuDan._profile.update(stamp=None, prompt=None)
        with PdfWriter() as pdf:
            pdf.add_blank_page(100, 100)
            pdf.write(VirtuDan.PROFILE_PDF)
        self.write_summary("first summary")

    def write_summary(self, text):
        Path(VirtuDan.PROFILE_SUMMARY).write_text(text, encoding="utf-8")

    def test_new_answer_is_used(self):
        self.assertNotIn("Comté", VirtuDan.build_system_message())
        qa_store.add_answer("Favourite cheese?", "Comté")
        self.assertIn("Comté", VirtuDan.build_system_message())

    def test_new_summary_is_used(self):
        self.assertIn("first summary", VirtuDan.build_system_message())
        self.write_summary("a different summary")
        message = VirtuDan.build_system_message()
        self.assertIn("a different summary", message)
        self.assertNotIn("first summary", message)

    def test_bad_or_missing_pdf_keeps_the_last_good_profile(self):
        VirtuDan.build_system_message()
        Path(VirtuDan.PROFILE_PDF).write_bytes(b"not a pdf")
        self.assertIn("first summary", VirtuDan.build_system_message())
        os.remove(VirtuDan.PROFILE_PDF)
        self.assertIn("first summary", VirtuDan.build_system_message())

    def test_backup_contains_the_answers(self):
        qa_store.add_answer("Favourite cheese?", "Comté")
        backup = self.folder / "backup.db"
        qa_store.main(["backup", str(backup)])
        qa_store.DB_PATH = backup
        self.assertIn("Comté", qa_store.all_answers())


if __name__ == "__main__":
    unittest.main()
