"""Subprocess worker for bounded local extraction; no external inference service."""
import json
import os
import subprocess
import sys
import zipfile
from pathlib import Path
from xml.etree import ElementTree

MAX_TEXT = 100000


def office(path):
    chunks = []
    with zipfile.ZipFile(path) as archive:
        if sum(x.file_size for x in archive.infolist()) > 100 * 1024 * 1024:
            raise ValueError("Documento muito grande após descompactação.")
        if path.suffix.lower() == ".docx":
            names = ["word/document.xml"]
        elif path.suffix.lower() == ".pptx":
            names = sorted(n for n in archive.namelist() if n.startswith("ppt/slides/slide") and n.endswith(".xml"))
        else:
            shared = []
            if "xl/sharedStrings.xml" in archive.namelist():
                root = ElementTree.fromstring(archive.read("xl/sharedStrings.xml"))
                for item in root:
                    shared.append("".join(node.text or "" for node in item.iter() if node.tag.rsplit("}", 1)[-1] == "t"))
            names = sorted(n for n in archive.namelist() if n.startswith("xl/worksheets/sheet") and n.endswith(".xml"))
            for name in names[:100]:
                root = ElementTree.fromstring(archive.read(name))
                rows = []
                for row in root.iter():
                    if row.tag.rsplit("}", 1)[-1] != "row":
                        continue
                    cells = []
                    for cell in row:
                        values = [node.text or "" for node in cell.iter() if node.tag.rsplit("}", 1)[-1] in ("t", "v")]
                        value = " ".join(values)
                        if cell.attrib.get("t") == "s" and value.isdigit():
                            value = shared[int(value)] if int(value) < len(shared) else value
                        cells.append(value)
                    rows.append(" | ".join(cells))
                chunks.append(name + "\n" + "\n".join(rows))
            return "\n\n".join(chunks)
        for name in names[:100]:
            root = ElementTree.fromstring(archive.read(name))
            paragraphs = []
            for paragraph in root.iter():
                if paragraph.tag.rsplit("}", 1)[-1] == "p":
                    paragraphs.append("".join(node.text or "" for node in paragraph.iter() if node.tag.rsplit("}", 1)[-1] == "t"))
            chunks.append("\n".join(paragraphs))
    return "\n\n".join(chunks)


def extract(path):
    suffix = path.suffix.lower()
    method = "text"
    warning = None
    if suffix in (".txt", ".md", ".csv", ".json"):
        raw = path.read_bytes()
        try:
            text = raw.decode("utf-8-sig")
        except UnicodeDecodeError:
            text = raw.decode("cp1252", errors="replace")
            warning = "Codificação convertida. Confira acentos e caracteres."
    elif suffix == ".pdf":
        from pypdf import PdfReader
        reader = PdfReader(path)
        text = "\n\n".join(page.extract_text() or "" for page in reader.pages[:100])
        method = "pdf_text"
        warning = "Leitura da camada de texto, limitada a 100 páginas. Páginas escaneadas e elementos visuais podem exigir descrição."
    elif suffix in (".docx", ".pptx", ".xlsx"):
        text = office(path)
        method = "office_xml"
        warning = "Texto extraído do documento; layout, imagens, fórmulas e relações de planilha não foram interpretados."
    elif suffix in (".png", ".jpg", ".jpeg", ".webp", ".gif", ".heic", ".heif"):
        script = Path(__file__).with_name("vision_ocr.swift")
        result = subprocess.run(["/usr/bin/swift", str(script), str(path)], capture_output=True, text=True, timeout=60)
        if result.returncode:
            raise ValueError("OCR indisponível.")
        text = json.loads(result.stdout)["text"]
        method = "apple_vision_ocr"
        warning = "OCR lê texto da imagem. Aparência, identidade visual e significado da imagem precisam de interpretação pelo agente ou descrição."
    else:
        from faster_whisper import WhisperModel
        import av
        with av.open(str(path)) as container:
            duration = (container.duration or 0) / av.time_base
            if duration > 600:
                raise ValueError("Áudio acima de 10 minutos.")
        model = WhisperModel(os.environ.get("SOWADS_WHISPER_MODEL", "base"), device="cpu", compute_type="int8", local_files_only=True)
        segments, info = model.transcribe(str(path), beam_size=3, vad_filter=True)
        text = " ".join(segment.text.strip() for segment in segments)
        method = "faster_whisper_local"
        warning = "Transcrição automática local. Revise nomes próprios, números e termos da marca."
    truncated = len(text) > MAX_TEXT
    text = text[:MAX_TEXT].strip()
    if truncated:
        warning = (warning or "") + " Texto limitado a 100 mil caracteres; original completo preservado."
    return {"text": text, "status": "ready" if text else "needs_input", "method": method,
            "warning": warning or (None if text else "Nenhum texto extraído; descreva o material. Exposição ao agente inclui o original.")}


if __name__ == "__main__":
    try:
        print(json.dumps(extract(Path(sys.argv[1])), ensure_ascii=False))
    except Exception:
        # Do not expose file paths, document contents or dependency diagnostics to the UI.
        print(json.dumps({"text": "", "status": "needs_input", "method": "unavailable",
                          "warning": "Leitura automática indisponível para este arquivo. Original preservado; adicione descrição ou transcrição."}))
