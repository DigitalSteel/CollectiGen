from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QThreadPool,Signal,Qt
from PySide6.QtWidgets import (
    QApplication,QComboBox,QDialog,QDialogButtonBox,QGridLayout,QHBoxLayout,QLabel,QLineEdit,
    QMessageBox,QPushButton,QSplitter,QTabWidget,QTextEdit,QVBoxLayout,QWidget,
)
from .status_notifications import FooterMessageBox as QMessageBox

from core import CharacterDatabase,CharacterReferenceIndex
from .components import BoundedSearchableComboBox
from .gallery import ReferenceGallery
from .modal_feedback import FeedbackEnabledDialog
from .workers import AsyncCallTask


def _tags(value: str) -> list[str]:
    return [item.strip() for item in value.split(",") if item.strip()]


class CharacterReferenceDialog(FeedbackEnabledDialog):
    feedback_workflow = "Character and style references"

    edit_image_data=Signal(str); force_ai_requested=Signal(object,str)

    def __init__(self,dataset_root: Path,characters: CharacterDatabase,parent=None):
        super().__init__(parent); self.dataset_root=Path(dataset_root); self.characters=characters
        self.index=None; self._build_task=None; self._search_after_build=False; self.pool=QThreadPool.globalInstance()
        self.setWindowTitle("Character and style references"); self.resize(1320,820)
        layout=QVBoxLayout(self)
        intro=QLabel("Find images that match known identities, outfits, visual styles, SDXL Tags, Plain Language Descriptions, folders, or filenames. Reuse common image data as prompt references.")
        intro.setWordWrap(True); layout.addWidget(intro)
        filters=QGridLayout(); self.character=BoundedSearchableComboBox(
            placeholder="Type any part of a character, alias, or source…",
            max_visible=12,
        ); self.character.setAccessibleName("Character filter"); self.character.addItem("Any character","")
        self.series=BoundedSearchableComboBox(
            placeholder="Type any part of a Character Source or alias…",
            max_visible=12,
        ); self.series.setAccessibleName("Character Source filter"); self.series.addItem("Any Character Source","")
        self.outfit=BoundedSearchableComboBox(
            placeholder="Type any part of an outfit or alias…",max_visible=12,
        ); self.outfit.setAccessibleName("Outfit filter"); self.outfit.addItem("Any outfit","")
        self.style=QComboBox()
        for label,value in (("Any style",""),("Original","original"),("Modified","modified"),("Cross-source","cross_source"),("Mixed","mixed"),("Unknown","unknown")): self.style.addItem(label,value)
        self.style_source=BoundedSearchableComboBox(
            placeholder="Type any part of a style source or alias…",
            max_visible=12,
        ); self.style_source.setAccessibleName("Style source filter"); self.style_source.addItem("Any style source","")
        for record in sorted(characters.characters.values(),key=lambda item:item.name.casefold()):
            series=characters.series.get(
                characters.character_source_id("character", record.id)
            )
            self.character.addItem(
                characters.character_label(record.id) or record.name,record.id,
                search_terms=(
                    *record.aliases,
                    *((series.name,*series.aliases) if series else ()),
                ),
            )
        for record in sorted(characters.series.values(),key=lambda item:item.name.casefold()):
            self.series.addItem(record.name,record.id,search_terms=record.aliases)
            self.style_source.addItem(
                record.name,record.id,search_terms=record.aliases,
            )
        for record in sorted(characters.outfits.values(),key=lambda item:item.name.casefold()):
            self.outfit.addItem(
                record.name,record.id,
                search_terms=(*record.aliases,*record.sdxl_tags),
            )
        self.required=QLineEdit(); self.required.setPlaceholderText("Must include SDXL Tags, comma-separated")
        self.excluded=QLineEdit(); self.excluded.setPlaceholderText("Must exclude SDXL Tags, comma-separated")
        self.text=QLineEdit(); self.text.setPlaceholderText("Search SDXL Tags, Plain Language Descriptions, folders, or filenames")
        filters.addWidget(QLabel("Character"),0,0); filters.addWidget(QLabel("Character Source"),0,1); filters.addWidget(QLabel("Outfit"),0,2); filters.addWidget(QLabel("Style"),0,3)
        filters.addWidget(self.character,1,0); filters.addWidget(self.series,1,1); filters.addWidget(self.outfit,1,2); filters.addWidget(self.style,1,3)
        filters.addWidget(QLabel("Style source"),2,0); filters.addWidget(self.style_source,3,0)
        filters.addWidget(self.required,3,1); filters.addWidget(self.excluded,3,2); filters.addWidget(self.text,3,3)
        layout.addLayout(filters)
        actions=QHBoxLayout(); self.status=QLabel("Build the reference index before searching."); self.status.setObjectName("mutedLabel")
        self.build_button=QPushButton("Build Index"); self.build_button.clicked.connect(self.build_index)
        search=QPushButton("Search"); search.setProperty("primary",True); search.clicked.connect(self.search)
        actions.addWidget(self.status,1); actions.addWidget(self.build_button); actions.addWidget(search); layout.addLayout(actions)
        splitter=QSplitter(Qt.Horizontal); self.gallery=ReferenceGallery(limit=60); self.gallery.edit_requested.connect(self.edit_image_data); self.gallery.force_ai_requested.connect(self.force_ai_requested); splitter.addWidget(self.gallery)
        results=QWidget(); result_layout=QVBoxLayout(results); tabs=QTabWidget(); self.common=QTextEdit(); self.common.setReadOnly(True); self.phrases=QTextEdit(); self.phrases.setReadOnly(True)
        tags_page=QWidget(); tags_layout=QVBoxLayout(tags_page); tags_layout.addWidget(self.common,1); copy_tags=QPushButton("Copy Common SDXL Tags"); copy_tags.clicked.connect(lambda:self.copy(self.common)); tags_layout.addWidget(copy_tags,0,Qt.AlignRight)
        phrase_page=QWidget(); phrase_layout=QVBoxLayout(phrase_page); phrase_layout.addWidget(self.phrases,1); copy_phrases=QPushButton("Copy Plain Language Descriptions"); copy_phrases.clicked.connect(lambda:self.copy(self.phrases)); phrase_layout.addWidget(copy_phrases,0,Qt.AlignRight)
        tabs.addTab(tags_page,"Common SDXL Tags"); tabs.addTab(phrase_page,"Plain Language Descriptions"); result_layout.addWidget(tabs); splitter.addWidget(results); splitter.setStretchFactor(0,3); splitter.setStretchFactor(1,2); layout.addWidget(splitter,1)
        buttons=QDialogButtonBox(QDialogButtonBox.Close); buttons.rejected.connect(self.reject); layout.addWidget(buttons)
        from .components import bind_status_footer
        bind_status_footer(self,self.status,title="Reference search")

    def build_index(self):
        if not self.dataset_root.is_dir():
            QMessageBox.information(self,"Open a library first","Choose the library used for this reference index before building character references."); return
        self.build_button.setEnabled(False); self.status.setText("Building the reference index in the background…")
        task=AsyncCallTask(lambda:CharacterReferenceIndex(self.dataset_root).build()); self._build_task=task
        task.signals.complete.connect(self.index_ready); task.signals.failed.connect(self.index_failed); self.pool.start(task)

    def index_ready(self,items):
        self.index=CharacterReferenceIndex(self.dataset_root); self.index.items=list(items); self.build_button.setEnabled(True)
        self.build_button.setText("Refresh Index")
        image_word="image" if len(items)==1 else "images"
        self.status.setText(f"Indexed {len(items):,} {image_word}.")
        if self._search_after_build: self._search_after_build=False; self.search()

    def index_failed(self,message):
        self.build_button.setEnabled(True); self.build_button.setText("Build Index"); self.status.setText("Reference index could not be built.")
        QMessageBox.critical(self,"Reference index failed",message)

    def search(self):
        if self.index is None:
            self._search_after_build=True; self.build_index(); return
        character_id=str(self.character.currentData() or ""); character=self.characters.characters.get(character_id)
        series_id=str(self.series.currentData() or ""); series=self.characters.series.get(series_id)
        results=self.index.search(
            character_id=character_id,character_name=character.name if character else self.character.currentText().replace("Any character","").strip(),
            series_name=series.name if series else self.series.currentText().replace("Any Character Source","").strip(),
            outfit_id=str(self.outfit.currentData() or ""),style_relationship=str(self.style.currentData() or ""),
            style_source_id=str(self.style_source.currentData() or ""),required_tags=_tags(self.required.text()),
            excluded_tags=_tags(self.excluded.text()),text=self.text.text(),
        )
        self.gallery.set_paths(item.image for item in results)
        common=self.index.common_tags(results); self.common.setPlainText(", ".join(f"{tag} ({count})" for tag,count in common))
        phrases=[]
        for item in results:
            for value in item.plain_language:
                if value not in phrases: phrases.append(value)
        self.phrases.setPlainText("\n\n".join(phrases[:250]))
        image_word="image" if len(results)==1 else "images"
        tag_word="Tag" if len(common)==1 else "Tags"
        description_word="Description" if len(phrases)==1 else "Descriptions"
        self.status.setText(f"Found {len(results):,} {image_word}, {len(common):,} common SDXL {tag_word}, and {len(phrases):,} distinct Plain Language {description_word}.")

    @staticmethod
    def copy(widget: QTextEdit):
        QApplication.clipboard().setText(widget.toPlainText())
