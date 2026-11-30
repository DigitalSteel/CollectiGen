"""Local alias preference and saved attribution for an explicit shared edit."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QHBoxLayout, QLabel, QLineEdit, QWidget
from core.decision_attribution import display_alias_of, normalize_display_alias
from core.library_profiles import LibraryRole


def shared_editor_scope(settings, image):
    if settings is None or not callable(getattr(settings, 'library_registry', None)):
        return False
    profile = settings.library_registry().profile_for_path(image)
    return profile is not None and profile.role in {LibraryRole.NETWORK_SHARED, LibraryRole.CLOUD_SYNCED}


def build_attribution_controls(editor):
    row = QWidget(editor)
    layout = QHBoxLayout(row)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.addWidget(QLabel('Display name for shared editor saves (optional):'))
    editor.decision_display_name = QLineEdit(display_alias_of(editor.settings))
    editor.decision_display_name.setPlaceholderText('Anonymous')
    editor.decision_display_name.setClearButtonEnabled(True)
    editor.decision_display_name.setMaxLength(64)
    editor.decision_display_name.setAccessibleName('Optional shared decision display name')
    editor.decision_display_name.setToolTip(
        'Saved only in this computer’s preferences. Save Changes attaches this name to '
        'the shared Image Knowledge editor save. Clear it for future anonymous saves. '
        'Existing records are not rewritten. This is not a verified identity. '
        'Do not enter private information you do not want other library users to see.'
    )
    layout.addWidget(editor.decision_display_name, 1)
    name = editor.record.annotation.decision_attribution.get('display_name', '')
    editor.record_attribution = QLabel(
        f'Last editor save: {name} (unverified display name)' if name else 'Last editor save: Anonymous'
    )
    editor.record_attribution.setTextFormat(Qt.PlainText)
    layout.addWidget(editor.record_attribution)
    enabled = shared_editor_scope(editor.settings, editor.record.image_path)
    row.setVisible(enabled)
    editor.decision_display_name.setEnabled(enabled)

    def save_preference():
        previous = display_alias_of(editor.settings)
        try:
            alias = normalize_display_alias(editor.decision_display_name.text())
            if alias == previous:
                editor.decision_display_name.setText(alias)
                return True
            editor.settings.shared_decision_display_name = alias
            editor.settings.save()
            editor.decision_display_name.setText(alias)
            return True
        except (OSError, ValueError, RuntimeError) as exc:
            if editor.settings is not None:
                editor.settings.shared_decision_display_name = previous
            editor.decision_display_name.setText(previous)
            editor._show_save_failure(f'Could not save the local display name: {exc}')
            return False
    editor._save_decision_display_name = save_preference
    editor.decision_display_name.editingFinished.connect(save_preference)
    return row
