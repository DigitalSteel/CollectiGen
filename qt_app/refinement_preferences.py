"""Retained post-detail preference write; image Save remains with its owner."""
from PySide6.QtCore import QObject, QEvent, QTimer
from PySide6.QtWidgets import QPushButton

from core.settings import DEFAULT_SETTINGS_PATH
from core.tag_preference_publication import TagPreferenceIntent, publish_tag_preferences
from .components import bind_status_footer
from .job_progress import bind_job_progress
from .status_notifications import FooterMessageBox
from .workers import CoordinatedCallTask


class EditorTagPreferencePublication(QObject):
    def __init__(self, editor, manager):
        super().__init__(editor)
        self.editor = editor; self.manager = manager; self.busy = False
        self._close_pending = False; self._terminal = []; self._progress = None
        self.retry = QPushButton('Retry Recent Tags', editor)
        self.retry.setToolTip('Retry saving recent/favorite Tags. Image changes remain pending until Save.')
        self.retry.clicked.connect(self.start); self.retry.hide()
        self._binding = bind_status_footer(editor, self.retry, follow_visibility=True)
        self._poll = QTimer(self); self._poll.setInterval(20); self._poll.timeout.connect(self._deliver)
        editor.installEventFilter(self)

    def eventFilter(self, watched, event):
        if watched is self.editor and event.type() == QEvent.Close and self.request_close():
            event.ignore(); return True
        return super().eventFilter(watched, event)

    def request_close(self):
        if not self.busy: return False
        self._close_pending = True
        return True  # Never detach/cancel an in-flight native publication.

    def start(self):
        editor = self.editor
        observation = getattr(editor, '_refinement_observation', None)
        if self.busy or editor.settings is None or observation is not None and observation.busy: return False
        settings = editor.settings
        try:
            if settings.load_report.requires_decision:
                raise ValueError('Resolve application settings recovery before saving recent Tags.')
            intent = TagPreferenceIntent(tuple(settings.favorite_sdxl_tags), tuple(settings.recent_sdxl_tags),
                                         tuple(editor._favorite_tags), tuple(editor._recent_tags))
        except (ValueError, TypeError, AttributeError) as exc:
            FooterMessageBox.warning(editor, 'Recent Tags Need Review', str(exc)); return False
        self._settings = settings; self._intent = intent; self._terminal = []
        terminal = self._terminal; path = DEFAULT_SETTINGS_PATH
        self._scope = self.manager.create_execution_scope()
        def write(job):
            try:
                if job.cancel_requested: raise InterruptedError('Recent Tags were not saved.')
                job.update(0, 0, 'Image changes remain pending until Save Changes')
                result = publish_tag_preferences(intent, path=path)
                terminal.append(('complete', result, False))
                return result
            except Exception as exc:
                terminal.append(('failed', str(exc), bool(getattr(exc, 'retryable', False))))
                raise
        task = CoordinatedCallTask(self.manager, 'Saving recent Tags', write,
                                   resource='io', execution_scope=self._scope)
        self._task = task; self.busy = True; self._close_pending = False
        self.retry.hide(); self._restore = []
        for name in ('tabs', 'save_button', 'save_next_button', 'previous_button', 'skip_button', 'undo_tag_button'):
            widget = getattr(editor, name, None)
            if widget is not None:
                self._restore.append((widget, widget.isEnabled())); widget.setEnabled(False)
        self._close = editor.cancel_button; self._close_text = self._close.text()
        self._close.setText('Close After Recent Tags')
        # Terminal box is read only after physical drain. It retains a known
        # publication result even if a global cancel discards the manager result.
        task.signals.cancelled.connect(lambda: self._stopped(terminal))
        try:
            self._progress = bind_job_progress(editor, task, title='Saving recent Tags', unit='preferences',
                cancel_button=self._close, drain_guard=self._scope.physically_drained,
                cancel_tooltip='Close this editor after recent-Tag saving finishes; the write is not interrupted.')
            task.start()
        except Exception as exc:
            terminal.append(('failed', str(exc), False))
        self._poll.start()
        return True

    def _stopped(self, terminal):
        if not terminal: terminal.append(('failed', 'Recent Tags were not confirmed saved. Reopen settings to review.', False))

    def _deliver(self):
        if not self._terminal or not self._scope.physically_drained(): return
        self._poll.stop(); outcome, result, retryable = self._terminal[-1]
        if self._progress is not None: self._progress.finish(self._task)
        self.busy = False
        for widget, enabled in self._restore: widget.setEnabled(enabled)
        self._close.setText(self._close_text); self._task = None
        if outcome == 'complete':
            intent = self._intent; settings = self._settings
            if (self.editor.settings is settings and
                (tuple(settings.favorite_sdxl_tags), tuple(settings.recent_sdxl_tags)) ==
                (intent.expected_favorites, intent.expected_recent)):
                settings.favorite_sdxl_tags = list(intent.favorites)
                settings.recent_sdxl_tags = list(intent.recent)
            note = (' Image changes still need Save Changes.' if self.editor.has_unsaved_changes()
                    else ' No image changes are pending.')
            if (self.editor.settings is not settings or
                (tuple(settings.favorite_sdxl_tags), tuple(settings.recent_sdxl_tags)) != (intent.favorites, intent.recent)):
                note += ' Local preferences changed while saving; reopen the editor to review them.'
                FooterMessageBox.warning(self.editor, 'Recent Tags Need Review', 'Reviewed recent Tags were saved; newer local choices were preserved.' + note)
            else:
                FooterMessageBox.information(self.editor, 'Recent Tags Saved', 'Reviewed recent Tags are saved.' + note)
        else:
            self.retry.setVisible(retryable)
            note = (' Image changes remain pending; Undo and Save Changes are available.'
                    if self.editor.has_unsaved_changes() else ' No image changes are pending.')
            title = 'Recent Tags Not Saved' if retryable else 'Recent Tags Need Review'
            FooterMessageBox.warning(self.editor, title, 'Recent Tags were not confirmed saved. ' + str(result) + note)
        if self._close_pending:
            self._close_pending = False; self.editor.reject()
