from __future__ import annotations

from pathlib import Path
from copy import deepcopy

from PySide6.QtCore import QEvent,QThreadPool,QTimer,Qt,Signal
from PySide6.QtWidgets import (
    QAbstractItemView,QCheckBox,QComboBox,QDialog,QDialogButtonBox,QFileDialog,QFrame,
    QHBoxLayout,QHeaderView,QLabel,QLineEdit,QMenu,QMessageBox,QProgressBar,
    QPushButton,QTableWidget,QTableWidgetItem,QTabWidget,QTextBrowser,QVBoxLayout,QWidget,
)
from .status_notifications import FooterMessageBox as QMessageBox

from core import LibraryRole,OrphanCompanionAuditor,RecycleRecord,TransferRecoveryRequired
from .components import bind_status_footer,compact_button,set_progress_bar,show_operation_in_progress
from .library_profile_dialog import LibraryDestinationDialog
from .modal_feedback import FeedbackEnabledDialog
from .workers import CancelableProgressCallTask
from .history_workflow import open_recycle_history, history_dialogs_busy, close_history_dialogs


class RecycleBinDialog(FeedbackEnabledDialog):
    """Paged recovery and explicit permanent-delete review for app-owned recycle."""

    feedback_workflow="Recycle and orphan recovery"
    changed=Signal()
    library_paths_changed=Signal(object)

    def __init__(self,state,parent=None):
        super().__init__(parent); self.state=state; self.settings=state.settings
        self.pool=QThreadPool.globalInstance(); self.page=0; self.audit_page=0
        self._task=None; self._operation_kind=""; self._audit_report=None
        self._record_scope=None
        self._close_after_work=False
        self._purge_receipts=[]
        self._purge_receipt_hold=False
        self._recycle_owner=(state,self.settings,state.recycle)
        self._recycle_active=None
        self._recycle_presenting=None
        self._recycle_admission=None
        self._recycle_returns=[]
        self._recycle_hold=False
        self._recycle_cleanup_hold=False
        self._recycle_finishing=False
        self._recycle_reading_busy=False
        self._recycle_closed=False
        self._recycle_pending_result=None
        self._recycle_close_readers=()
        self._recycle_intent_busy=False
        self._recycle_modal_busy=False
        self._recycle_intent_context=None
        self._recycle_intent_readers=()
        self._recycle_history_returns=[]
        self._recycle_action_errors=[]
        self._original_evidence=()
        self._original_evidence_page=0
        self._audit_roots=self._managed_audit_roots()
        self.setWindowTitle("Recycle Bin and Orphan Recovery")
        self.resize(1180,760); self.setMinimumSize(900,600)
        root=QVBoxLayout(self)
        title=QLabel("Recycle Bin and Orphan Recovery"); title.setObjectName("pageTitle")
        from .components import ContextHelpButton
        from .help_content import section_help
        heading=QHBoxLayout();heading.addWidget(title,1)
        self.help_button=ContextHelpButton("Recycle and Orphan Recovery",section_help("recycle-recovery"),self,
            learning_context="recycle-recovery",focus_scope=self)
        heading.addWidget(self.help_button);root.addLayout(heading)
        intro=QLabel(
            "Recycle is separate from libraries, Ingest, Problems, and protected backups. "
            "Moves preserve the complete recognized file family and a verified return path. "
            "Permanent deletion is available only here after a fresh exact-file preview."
        )
        intro.setWordWrap(True); intro.setObjectName("mutedLabel"); root.addWidget(intro)
        self.tabs=QTabWidget(); root.addWidget(self.tabs,1)
        self._build_recycle_tab(); self._build_orphan_tab()
        evidence_row=QHBoxLayout()
        self.review_original_button=compact_button(QPushButton("Review Original Outcomes"))
        self.review_original_button.setToolTip("Inspect retained outcomes from this window without checking or changing files.")
        self.review_original_button.clicked.connect(self._review_original_outcomes)
        evidence_row.addWidget(self.review_original_button)
        self.evidence_previous=compact_button(QPushButton("Previous Evidence Page"))
        self.evidence_next=compact_button(QPushButton("Next Evidence Page"))
        self.evidence_page_label=QLabel()
        self.evidence_previous.clicked.connect(lambda:self._change_evidence_page(-1))
        self.evidence_next.clicked.connect(lambda:self._change_evidence_page(1))
        evidence_row.addStretch();evidence_row.addWidget(self.evidence_previous)
        evidence_row.addWidget(self.evidence_page_label);evidence_row.addWidget(self.evidence_next)
        root.addLayout(evidence_row)
        self.original_details=QTextBrowser();self.original_details.setMaximumHeight(190)
        self.original_details.setAccessibleName("Original Recycle outcomes, read-only")
        self.original_details.setOpenLinks(False);self.original_details.hide()
        root.addWidget(self.original_details)
        for control in (self.evidence_previous,self.evidence_next,self.evidence_page_label):control.hide()
        self.progress=QProgressBar(); self.progress.hide(); root.addWidget(self.progress)
        self.operation_status=QLabel(); self.operation_status.setWordWrap(True)
        self.operation_status.setObjectName("mutedLabel")
        self.cancel_button=compact_button(QPushButton("Cancel Safely")); self.cancel_button.hide()
        self.cancel_button.clicked.connect(self.cancel_work)
        operation_row=QHBoxLayout(); operation_row.addWidget(self.operation_status,1); operation_row.addWidget(self.cancel_button)
        bind_status_footer(
            self,self.operation_status,self.progress,self.cancel_button,title="Recycle activity",
        )
        root.addLayout(operation_row)
        buttons=QDialogButtonBox(QDialogButtonBox.Close); buttons.rejected.connect(self.reject)
        root.addWidget(buttons)
        for control in (*self.findChildren(QPushButton),self.search,self.audit_search,
                        self.records.viewport(),self.audit_table.viewport(),self.records,self.audit_table,self.tabs.tabBar()):
            control.installEventFilter(self)
        self.refresh_records()

    def _build_recycle_tab(self):
        tab=QWidget(); layout=QVBoxLayout(tab)
        filters=QHBoxLayout()
        self.search=QLineEdit(); self.search.setPlaceholderText("Filter by filename, original folder, or recovery status…")
        self.search.setAccessibleName("Filter Recycle Bin items")
        self.search_timer=QTimer(self); self.search_timer.setSingleShot(True); self.search_timer.setInterval(160)
        self.search.textChanged.connect(self._recycle_filter_edited)
        self.search_timer.timeout.connect(self._reset_recycle_page)
        refresh=compact_button(QPushButton("Refresh")); refresh.clicked.connect(self.refresh_records)
        self.all_records_button=compact_button(QPushButton("Show All Recycle Items"))
        self.all_records_button.clicked.connect(self.show_all_records)
        self.all_records_button.hide()
        filters.addWidget(self.search,1); filters.addWidget(self.all_records_button); filters.addWidget(refresh); layout.addLayout(filters)
        self.recycle_status=QLabel(); self.recycle_status.setWordWrap(True); self.recycle_status.setObjectName("mutedLabel")
        layout.addWidget(self.recycle_status)
        self.records=QTableWidget(0,5)
        self.records.setHorizontalHeaderLabels(("Original item","Kind","Original folder","Recycled","Status"))
        self.records.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.records.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.records.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.records.verticalHeader().hide(); self.records.horizontalHeader().setSectionResizeMode(0,QHeaderView.ResizeToContents)
        self.records.horizontalHeader().setSectionResizeMode(1,QHeaderView.ResizeToContents)
        self.records.horizontalHeader().setSectionResizeMode(2,QHeaderView.Stretch)
        self.records.horizontalHeader().setSectionResizeMode(3,QHeaderView.ResizeToContents)
        self.records.horizontalHeader().setSectionResizeMode(4,QHeaderView.ResizeToContents)
        self.records.setAccessibleName("Recycle Bin items")
        self.records.itemSelectionChanged.connect(self._update_recycle_actions)
        self.records.setContextMenuPolicy(Qt.CustomContextMenu)
        self.records.customContextMenuRequested.connect(self._show_recycle_menu)
        layout.addWidget(self.records,1)
        pager=QHBoxLayout(); self.previous=compact_button(QPushButton("Previous Page")); self.next=compact_button(QPushButton("Next Page"))
        self.page_label=QLabel("No items"); self.page_label.setAlignment(Qt.AlignCenter)
        self.previous.clicked.connect(lambda:self._change_recycle_page(-1)); self.next.clicked.connect(lambda:self._change_recycle_page(1))
        pager.addWidget(self.previous); pager.addWidget(self.page_label,1); pager.addWidget(self.next); layout.addLayout(pager)
        actions=QHBoxLayout()
        self.restore_button=compact_button(QPushButton("Restore Original Location"),primary=True)
        self.ingest_button=compact_button(QPushButton("Move to Ingest…"))
        self.library_button=compact_button(QPushButton("Move to Library…"))
        self.purge_button=compact_button(QPushButton("Permanently Delete…"))
        self.restore_button.clicked.connect(self.restore_selected)
        self.ingest_button.clicked.connect(self.route_selected_ingest)
        self.library_button.clicked.connect(self.route_selected_library)
        self.purge_button.clicked.connect(self.purge_selected)
        actions.addWidget(self.restore_button); actions.addWidget(self.ingest_button)
        actions.addWidget(self.library_button); actions.addStretch(1); actions.addWidget(self.purge_button)
        layout.addLayout(actions); self.tabs.addTab(tab,"Recycle Bin")

    def _build_orphan_tab(self):
        tab=QWidget(); layout=QVBoxLayout(tab)
        intro=QLabel(
            "This audit only reports adjacent .tags.json, TXT, and XMP companions whose image is not resolved. "
            "Ambiguous stems, unsupported image formats, placeholders, and app-owned backup or recovery areas are held for review. The scan never writes."
        )
        intro.setWordWrap(True); intro.setObjectName("mutedLabel"); layout.addWidget(intro)
        toolbar=QHBoxLayout()
        self.audit_search=QLineEdit(); self.audit_search.setPlaceholderText("Filter the audit report…")
        self.audit_search.textChanged.connect(self._reset_audit_page)
        managed=compact_button(QPushButton("Audit Managed Locations"),primary=True); managed.clicked.connect(self.audit_managed)
        choose=compact_button(QPushButton("Audit Folder…")); choose.clicked.connect(self.audit_folder)
        toolbar.addWidget(self.audit_search,1); toolbar.addWidget(managed); toolbar.addWidget(choose); layout.addLayout(toolbar)
        self.audit_status=QLabel("Run an audit to build a report. No files will change.")
        self.audit_status.setWordWrap(True); self.audit_status.setObjectName("mutedLabel"); layout.addWidget(self.audit_status)
        self.audit_table=QTableWidget(0,4)
        self.audit_table.setHorizontalHeaderLabels(("Companion","Classification","Folder","Review outcome"))
        self.audit_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.audit_table.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.audit_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.audit_table.verticalHeader().hide()
        self.audit_table.horizontalHeader().setSectionResizeMode(0,QHeaderView.ResizeToContents)
        self.audit_table.horizontalHeader().setSectionResizeMode(1,QHeaderView.ResizeToContents)
        self.audit_table.horizontalHeader().setSectionResizeMode(2,QHeaderView.Stretch)
        self.audit_table.horizontalHeader().setSectionResizeMode(3,QHeaderView.Stretch)
        self.audit_table.setAccessibleName("Orphan companion audit report")
        self.audit_table.itemSelectionChanged.connect(self._update_orphan_actions)
        layout.addWidget(self.audit_table,1)
        pager=QHBoxLayout(); self.audit_previous=compact_button(QPushButton("Previous Page")); self.audit_next=compact_button(QPushButton("Next Page"))
        self.audit_page_label=QLabel("No report"); self.audit_page_label.setAlignment(Qt.AlignCenter)
        self.audit_previous.clicked.connect(lambda:self._change_audit_page(-1)); self.audit_next.clicked.connect(lambda:self._change_audit_page(1))
        pager.addWidget(self.audit_previous); pager.addWidget(self.audit_page_label,1); pager.addWidget(self.audit_next); layout.addLayout(pager)
        self.recycle_orphans_button=compact_button(QPushButton("Move Selected Verified Orphans to Recycle Bin…"),primary=True)
        self.recycle_orphans_button.clicked.connect(self.recycle_selected_orphans)
        layout.addWidget(self.recycle_orphans_button,0,Qt.AlignRight)
        self.tabs.addTab(tab,"Orphan Companion Audit")

    def _managed_audit_roots(self):
        values=[]
        for profile in self.settings.library_registry().profiles:
            if str(profile.root or "").strip(): values.append(Path(profile.root))
        ingest=str(getattr(self.settings,"ingest_directory","") or "").strip()
        if ingest: values.append(Path(ingest))
        return tuple(dict.fromkeys(values))

    def _page_size(self):
        return max(12,min(200,int(getattr(self.settings,"gallery_page_size",24))))

    def _selected_record_ids(self):
        return tuple(dict.fromkeys(
            str(item.data(Qt.UserRole) or "") for item in self.records.selectedItems()
            if item.column()==0 and item.data(Qt.UserRole)
        ))

    def _record_selection_ready(self):
        rows={item.row() for item in self.records.selectedItems()}
        return bool(rows) and all(
            self.records.item(row,0) is not None
            and self.records.item(row,0).data(Qt.UserRole+1)=="active"
            for row in rows
        )

    def _selected_orphan_paths(self):
        return tuple(dict.fromkeys(
            Path(str(item.data(Qt.UserRole))) for item in self.audit_table.selectedItems()
            if item.column()==0 and item.data(Qt.UserRole)
            and bool(item.data(Qt.UserRole+1))
        ))

    def _refresh_records_after_reading(self):
        if not self._recycle_before_effect():return
        context=self._recycle_context()
        page_reader=self._recycle_owner[2].page;root_reader=self._recycle_owner[2].validate_root
        try:
            page=page_reader(
                query=self.search.text(),page=self.page,page_size=self._page_size(),
                **({"record_ids":self._record_scope} if self._record_scope is not None else {}),
            )
            if not self._recycle_context_current(context) or self._new_recycle_reading(self._recycle_intent_readers):self._abandon_recycle_request();return
            root=root_reader()
            if not self._recycle_context_current(context) or self._new_recycle_reading(self._recycle_intent_readers):self._abandon_recycle_request();return
        except Exception as error:
            if not self._recycle_context_current(context):self._abandon_recycle_request();return
            self.records.setRowCount(0); self.recycle_status.setText(str(error))
            self.page_label.setText("Recycle Bin unavailable")
            self.previous.setEnabled(False); self.next.setEnabled(False)
            self._update_recycle_actions(); return
        self.page=page.page; self.records.setRowCount(len(page.items))
        for row,record in enumerate(page.items):
            values=(
                Path(record.original_path).name,
                "Orphan companion" if record.kind=="orphan" else "Image family",
                str(Path(record.original_path).parent),record.recycled_at,
                record.status.replace("_"," ").title(),
            )
            for column,value in enumerate(values):
                item=QTableWidgetItem(value); item.setToolTip(
                    "\n".join((record.original_path,record.current_path,record.recovery)).strip()
                )
                if column==0:
                    item.setData(Qt.UserRole,record.id)
                    item.setData(Qt.UserRole+1,record.status)
                self.records.setItem(row,column,item)
        pages=max(1,(page.total+page.page_size-1)//page.page_size)
        self.page_label.setText(f"Page {page.page+1} of {pages}" if page.total else "Recycle Bin is empty")
        self.previous.setEnabled(page.page>0); self.next.setEnabled(page.page+1<pages)
        issue=(" • "+" • ".join(page.issues[:2])) if page.issues else ""
        scope_note=f"Recorded completion: {len(self._record_scope):,} exact items • " if self._record_scope is not None else ""
        self.recycle_status.setText(scope_note+f"Recoverable items: {page.total:,} • {root}{issue}")
        self._update_recycle_actions()

    def _focus_record_ids_after_reading(self,record_ids):
        if self._task is not None or history_dialogs_busy(self):
            raise RuntimeError("Finish the current Recycle operation before changing its exact scope.")
        exact=tuple(dict.fromkeys(record_ids))
        if not exact or len(exact)>10000 or any(not isinstance(value,str) or not value for value in exact):
            raise ValueError("Choose exact recorded Recycle items.")
        self._record_scope=exact
        self.all_records_button.show()
        self.page=0
        self.search.clear()
        self.tabs.setCurrentIndex(0)
        if not self._adopt_recycle_view_change({0:exact,4:"",6:0,8:0}):return
        self._refresh_records_after_reading()

    def _show_all_records_after_reading(self):
        if self._task is not None or history_dialogs_busy(self):return
        self._record_scope=None
        self.all_records_button.hide()
        self.page=0
        if not self._adopt_recycle_view_change({0:None,6:0}):return
        self._refresh_records_after_reading()

    def _reset_recycle_page_after_reading(self):
        self.page=0
        if self._adopt_recycle_view_change({6:0}):self._refresh_records_after_reading()

    def _change_recycle_page_after_reading(self,direction):
        self.page=max(0,self.page+int(direction))
        if self._adopt_recycle_view_change({6:self.page}):self._refresh_records_after_reading()

    def _update_recycle_actions(self):
        selected=self._record_selection_ready() and self._task is None and not history_dialogs_busy(self) and not self._recycle_hold
        for control in (self.restore_button,self.ingest_button,self.library_button,self.purge_button):
            control.setEnabled(selected)
        if self._purge_receipt_hold:self.purge_button.setEnabled(False)

    def _show_recycle_menu_after_reading(self,position):
        menu=QMenu(self); restore=menu.addAction("Restore Original Location")
        ingest=menu.addAction("Move to Ingest…"); library_=menu.addAction("Move to Library…")
        menu.addSeparator(); purge=menu.addAction("Permanently Delete…")
        enabled=self._record_selection_ready() and self._task is None and not history_dialogs_busy(self) and not self._recycle_hold
        for action in (restore,ingest,library_,purge): action.setEnabled(enabled)
        if self._purge_receipt_hold:purge.setEnabled(False)
        chosen=self._recycle_dialog_intent(lambda:menu.exec(self.records.viewport().mapToGlobal(position)))
        if chosen is restore:self._restore_selected_after_reading()
        elif chosen is ingest:self._route_selected_ingest_after_reading()
        elif chosen is library_:self._route_selected_library_after_reading()
        elif chosen is purge:self._purge_selected_after_reading()

    def _confirm_route_after_reading(self,title: str,plans,destination: Path) -> tuple[bool,bool]:
        members=[member for plan in plans for member in plan.transfer.members]
        required=sum(plan.transfer.required_bytes for plan in plans)
        modes=", ".join(sorted({plan.transfer.mode for plan in plans}))
        boundary_required=any(
            plan.boundary_decision is not None
            and plan.boundary_decision.requires_explicit_confirmation
            for plan in plans
        )
        box=QMessageBox(QMessageBox.Question,title,
            f"Move the reviewed Recycle Bin items?\nItems: {len(plans):,} • Files: {len(members):,}\n\nDestination: {destination}\nTransfer modes: {modes}\nAdditional space required: {required:,} bytes",
            QMessageBox.NoButton,self)
        proceed=box.addButton("Move Exact Files",QMessageBox.AcceptRole)
        cancel=box.addButton(QMessageBox.Cancel)
        box.setDefaultButton(cancel); box.setEscapeButton(cancel)
        box.setDetailedText("\n".join(
            f"{member.source}  →  {member.target}" for member in members
        ))
        confirmation=None
        if boundary_required:
            confirmation=QCheckBox(
                "I reviewed the exact files, destination role, and Local Only boundary crossing."
            )
            confirmation.setAccessibleName("Confirm exact Local Only boundary transfer")
            proceed.setEnabled(False); confirmation.toggled.connect(proceed.setEnabled)
            box.setCheckBox(confirmation)
        box.exec()
        accepted=box.clickedButton() is proceed
        return accepted,bool(boundary_required and confirmation is not None and confirmation.isChecked())

    def _restore_selected_after_reading(self):
        records=self._recycle_selected_records()
        if not records:return
        self._review_record_action("restore", records)

    def _restore_legacy_selected(self,records):
        if not self._recycle_before_effect():return
        destinations="\n".join(
            f"{item.current}  →  {item.original}"
            for record in records for item in record.files
        )
        registry=self.settings.library_registry()
        boundary_required=any(
            (profile:=registry.get(record.source_profile_id)) is not None
            and profile.recognized_role is not None
            and profile.recognized_role is not LibraryRole.LOCAL_ONLY
            for record in records if record.source_profile_id
        )
        if not self._confirm_exact("Restore Original Locations",
            f"Restore these Recycle Bin items to their recorded original paths?\nItems to restore: {len(records):,}",
            destinations,"Restore Items",boundary_required=boundary_required):
            return
        self._start_record_operation(
            "restore",records,boundary_confirmed=boundary_required,
        )

    def _route_selected_ingest_after_reading(self):
        records=self._recycle_selected_records()
        if not records:return
        raw=str(getattr(self.settings,"ingest_directory","") or "").strip()
        if not raw or not Path(raw).is_dir():
            QMessageBox.information(self,"Configure Ingest","Choose an available Ingest folder in Setup first."); return
        self._review_record_action("ingest",records,Path(raw))

    def _route_selected_library_after_reading(self):
        records=self._recycle_selected_records()
        if not records:return
        factory=LibraryDestinationDialog
        def choose():
            dialog=factory(self.settings.library_registry(),self,
                active_library_id=self.settings.active_library_id,source_count=len(records))
            return dialog if dialog.exec()==QDialog.Accepted and dialog.profile is not None else None
        dialog=self._recycle_dialog_intent(choose)
        if dialog is None:return
        profile=deepcopy(dialog.profile)
        destination=Path(profile.root)
        self._review_record_action(
            "library",records,destination,destination_profile=profile,
        )

    def _review_record_action(self,kind,records,destination=None,*,destination_profile=None):
        if self._task is not None or history_dialogs_busy(self) or not records:return
        if not self._recycle_before_effect():return
        records=deepcopy(tuple(records))
        action={"restore":"restore_origin","ingest":"route_ingest","library":"route_library"}[kind]
        label=f"Reviewing exact Recycle recovery: {len(records):,} item(s)"
        started,active=self._begin_recycle_operation(label)
        if not started:show_operation_in_progress(self,active);return
        service=self._recycle_owner[2]
        preview_history=service.preview_history
        def work(progress,should_cancel):
            previews={}
            for index,record in enumerate(records,1):
                if should_cancel():raise InterruptedError("Recycle review cancelled before writing")
                previews[record.id]=preview_history(record.id,action=action,
                    destination=destination,destination_profile=destination_profile,should_cancel=should_cancel)
                progress(index,len(records),Path(record.original_path).name)
            return previews
        def reviewed(previews):
            self._finish_task()
            if self._close_after_work:
                self._notify_background_work_finished();return
            if not self._recycle_before_effect():return
            native={key:value for key,value in previews.items() if value is not None}
            if native and len(native)!=len(records):
                self.operation_status.setText("Select recorded image families separately from legacy or orphan recovery; nothing changed.")
                return
            if not native:
                if kind=="restore":self._restore_legacy_selected(records)
                else:self._start_route_preview(kind,records,destination,destination_profile=destination_profile)
                return
            self._open_reviewed_recycle_history(records,action,destination,destination_profile,native)
        self._start_task(label,work,reviewed)

    def _history_busy_changed(self,busy):
        self.tabs.setEnabled(not busy and self._task is None and not self._recycle_hold and not self._recycle_closed)
        self._update_recycle_actions();self._update_orphan_actions()
        self._sync_evidence_controls()

    def _history_restored(self,outcomes):
        self._receive_recycle_history({"context":self._recycle_context(),"readers":self._recycle_reading_windows()},outcomes)

    def _history_restored_after_reading(self,outcomes):
        completed=tuple(value for value in outcomes if value.status=="complete")
        if completed:
            paths=tuple(dict.fromkeys(Path(path) for value in completed
                for path in (value.previous_path,value.current_path) if path is not None))
            self.library_paths_changed.emit(paths)
        self._refresh_records_after_reading()
        self.operation_status.setText(" · ".join(f"{status}: {sum(value.status==status for value in outcomes)}"
            for status in dict.fromkeys(value.status for value in outcomes)))

    def _purge_selected_after_reading(self):
        if self._task is not None or history_dialogs_busy(self) or self._purge_receipt_hold:return
        ids=self._selected_record_ids()
        context=self._recycle_context();planner=self._recycle_owner[2].preview_purge
        try: plan=planner(ids)
        except Exception as error:
            if not self._recycle_context_current(context):self._abandon_recycle_request();return
            QMessageBox.warning(self,"Permanent deletion unavailable",str(error)); return
        if not self._recycle_context_current(context) or self._new_recycle_reading(self._recycle_intent_readers):
            self._abandon_recycle_request();return
        if not plan.ready:
            QMessageBox.warning(self,"Permanent deletion unavailable",
                "The exact current identity, path, or recovery state is uncertain. Nothing can be deleted.\n\n"+"\n".join(plan.errors))
            return
        detail="\n".join(f"{item.source}  [{item.sha256}]" for item in plan.members)
        if not self._confirm_exact(
            "Permanently Delete Reviewed Files",
            f"Permanently delete these Recycle Bin items?\nFiles to delete: {len(plan.members):,} • Recycle Bin items: {len(plan.entry_ids):,}\n\nThis cannot be undone. No library, Ingest, Problems, backup, or unresolved path is eligible.",
            detail,"Permanently Delete",destructive=True,
        ):
            return
        self._start_purge(plan)

    def _confirm_exact_after_reading(
        self,title,text,detail,accept_label,*,destructive=False,
        boundary_required=False,
    ):
        icon=QMessageBox.Critical if destructive else QMessageBox.Question
        box=QMessageBox(icon,title,text,QMessageBox.NoButton,self)
        proceed=box.addButton(accept_label,QMessageBox.DestructiveRole if destructive else QMessageBox.AcceptRole)
        cancel=box.addButton(QMessageBox.Cancel); box.setDefaultButton(cancel); box.setEscapeButton(cancel)
        confirmation=None
        if boundary_required:
            confirmation=QCheckBox(
                "I reviewed every file, original storage role, and Local Only boundary crossing."
            )
            confirmation.setAccessibleName("Confirm exact Local Only boundary restore")
            proceed.setEnabled(False); confirmation.toggled.connect(proceed.setEnabled)
            box.setCheckBox(confirmation)
        box.setDetailedText(detail); box.exec()
        return box.clickedButton() is proceed and (
            confirmation is None or confirmation.isChecked()
        )

    def _start_route_preview(
        self,kind: str,records,destination: Path,*,destination_profile=None,
    ):
        if self._task is not None or history_dialogs_busy(self) or not records:return
        if not self._recycle_before_effect():return
        label=f"Previewing Recycle Bin items for {kind}: {len(records):,}"
        started,active=self._begin_recycle_operation(label)
        if not started:show_operation_in_progress(self,active); return
        service=self._recycle_owner[2]
        preview_route=service.preview_route
        def work(progress,should_cancel):
            plans=[]; errors=[]
            for index,record in enumerate(records,1):
                if should_cancel():raise InterruptedError("Recycle route preview cancelled safely")
                try:
                    plan=preview_route(
                        record.id,destination,route=kind,
                        destination_profile=destination_profile,
                        should_cancel=should_cancel,
                    )
                    if not plan.ready:
                        errors.extend(
                            f"{Path(record.original_path).name}: {value}"
                            for value in plan.errors
                        )
                    plans.append(plan)
                except InterruptedError:raise
                except Exception as error:
                    errors.append(f"{Path(record.original_path).name}: {error}")
                progress(index,len(records),Path(record.original_path).name)
            return {
                "kind":kind,"records":records,"destination":destination,
                "plans":plans,"errors":errors,
            }
        self._start_task(label,work,self._route_preview_complete)

    def _route_preview_complete(self,result):
        self._finish_task()
        if self._close_after_work:return
        if not self._recycle_before_effect():return
        plans=list(result.get("plans",())); records=list(result.get("records",()))
        errors=list(result.get("errors",()))
        if errors or len(plans)!=len(records):
            self.operation_status.setText("Route preview needs attention • nothing moved")
            QMessageBox.warning(
                self,"Complete route is not ready",
                f"The exact {len(records):,}-item scope was held; nothing moved.\n\n"+"\n".join(errors[:12]),
            )
            return
        kind=str(result["kind"]); destination=Path(result["destination"])
        context=self._recycle_context()
        accepted,boundary_confirmed=self._confirm_route(
            "Move Recycle Items to Ingest" if kind=="ingest" else
            "Move Recycle Items to Named Library",
            plans,destination,
        )
        if not accepted:
            if self._recycle_context_current(context):self.operation_status.setText("Route cancelled before writing")
            return
        self._start_record_operation(
            kind,records,destination,plans=plans,
            boundary_confirmed=boundary_confirmed,
        )

    def _start_record_operation(
        self,kind: str,records,destination: Path|None=None,*,plans=(),
        boundary_confirmed: bool=False,
    ):
        if self._task is not None or history_dialogs_busy(self):return
        if not self._recycle_before_effect():return
        label={"restore":"Restoring recycle items","ingest":"Moving recycle items to Ingest","library":"Moving recycle items to a named library"}[kind]
        started,active=self._begin_recycle_operation(label)
        if not started:show_operation_in_progress(self,active); return
        route_plans={plan.record_id:plan for plan in plans}
        known={"kind":kind,"raw":[],"records":[],"invalid":False}
        service=self._recycle_owner[2]
        apply_record=service.restore if kind=="restore" else service.route
        def work(progress,should_cancel):
            completed=[]; errors=[]; cancelled=False
            for index,record in enumerate(records,1):
                if should_cancel():cancelled=True; break
                try:
                    if kind=="restore":
                        value=apply_record(
                            record.id,boundary_confirmed=boundary_confirmed,
                            should_cancel=should_cancel,
                        )
                    else:
                        value=apply_record(
                            record.id,destination,route=kind,
                            preview=route_plans.get(record.id),
                            boundary_confirmed=boundary_confirmed,
                            should_cancel=should_cancel,
                        )
                    self._retain_recycle_return(known,record.id,value,
                        "restored" if kind=="restore" else "routed_"+kind)
                    completed.append(record.id)
                except InterruptedError:cancelled=True; break
                except TransferRecoveryRequired as error:
                    errors.append(f"{Path(record.original_path).name}: {error}"); break
                except Exception as error:errors.append(f"{Path(record.original_path).name}: {error}")
                if known["invalid"]:break
                progress(index,len(records),Path(record.original_path).name)
            return {"completed":completed,"errors":errors,"cancelled":cancelled,"kind":kind}
        self._start_task(label,work,self._record_operation_complete,known=known)

    @staticmethod
    def _retain_recycle_return(known,identity,value,status,*,original_path=None):
        known["raw"].append((identity,value))
        known["invalid"]=True
        if (type(value) is not RecycleRecord or value.status!=status or not value.id
                or (original_path is None and value.id!=identity)
                or (original_path is not None and value.original_path!=str(original_path))
                or not (value.move_operation_id if status=="active" else value.routed_operation_id)):
            raise ValueError("The original operation returned an unverified receipt. Retain its evidence; further operations are held.")
        known["records"].append(deepcopy(value));known["invalid"]=False

    def _start_purge(self,plan):
        if self._task is not None or self._purge_receipt_hold:return
        if not self._recycle_before_effect():return
        apply_purge=self.state.recycle.apply_purge
        label=f"Permanently deleting {len(plan.members):,} reviewed file(s)"
        started,active=self._begin_recycle_operation(label)
        if not started:show_operation_in_progress(self,active); return
        receipt={"plan":plan,"apply_purge":apply_purge,"terminal":"","error":""}
        self._purge_receipts.append(receipt)
        def work(progress,should_cancel):
            receipt.setdefault("task",self._task)
            if receipt["terminal"]:
                raise InterruptedError("The earlier purge delivery was already settled; no operation will replay.")
            try:
                progress(0,len(plan.members),"Rechecking exact file identities")
                result=apply_purge(plan,should_cancel=should_cancel)
                # Preserve the actual return before progress, validation or any
                # following refresh/display can fail. Signals are not receipts.
                receipt["raw_return"]=result
                receipt["records"]=self._checked_purge_receipt(plan,result)
                receipt["projection"]={"completed":[item.id for item in receipt["records"]],"errors":[],"cancelled":False,"kind":"purge"}
                progress(len(plan.members),len(plan.members),"Permanent deletion committed")
                return receipt["projection"]
            except Exception as error:
                receipt["error"]=str(error)
                self._purge_receipt_hold=True
                raise
        def completed(_payload):
            receipt.setdefault("task",self._task)
            if receipt["terminal"] or receipt["task"] is None or receipt["task"] is not self._task:return
            receipt["terminal"]="complete"
            if "projection" not in receipt:
                self._purge_receipt_hold=True
                self._task_failed("No actual checked permanent-delete receipt was captured. Further deletion is held.")
                return
            try:self._record_operation_complete(deepcopy(receipt["projection"]))
            except Exception as error:
                receipt["presentation_error"]=str(error)
                self._purge_receipt_hold=True
                self.operation_status.setText(self._purge_receipt_notice()+" The following display failed; further deletion is held.")
                self._update_recycle_actions()
        try:self._start_task(label,work,completed)
        finally:receipt.setdefault("task",self._task)

    @staticmethod
    def _checked_purge_receipt(plan,result):
        if (type(result) is not tuple or len(result)!=len(plan.entry_ids)
                or any(type(item) is not RecycleRecord or item.status!="purged"
                       or type(item.routed_operation_id) is not str or not item.routed_operation_id
                       for item in result)
                or tuple(item.id for item in result)!=plan.entry_ids
                or len(set(plan.entry_ids))!=len(plan.entry_ids)
                or len({item.routed_operation_id for item in result})!=1):
            raise ValueError("The actual permanent-delete return is not a complete exact reviewed receipt. Keep its original evidence; further deletion is held.")
        return deepcopy(result)

    def _purge_receipt_notice(self):
        if not self._purge_receipts:return ""
        receipt=self._purge_receipts[-1]
        if "records" not in receipt:return ""
        return f"Original permanent-delete receipt retained for {len(receipt['records']):,} exact item(s); a later task signal does not undo it."

    def _start_task(self,label,callable_,completed,*,known=None):
        if self._task is not None or self._recycle_closed or self._recycle_hold or self._recycle_reading_busy:
            self._release_admission();return
        row=self._recycle_admission or self._new_task_context(label)
        self._recycle_admission=None
        if not self._task_context_current(row):
            self._release_admission(row);self._hold_task_context("The original Recycle source changed; no new task was submitted.");return
        row.update(label=label,returned={},terminal="",cancel_attempted=False,callback=completed,known=known or {})
        def capture(progress,should_cancel):
            if row["terminal"]:raise InterruptedError("The original task delivery is already settled; no operation will replay.")
            try:
                value=callable_(progress,should_cancel)
                row["returned"]["value"]=value
                try:row["snapshot"]=deepcopy(value)
                except Exception as error:row["snapshot_error"]=str(error)
                return value
            except Exception as error:
                row["returned"]["error"]=str(error);raise
        task=CancelableProgressCallTask(capture);row["task"]=task
        self._recycle_active=row;self._task=task; self._operation_kind=label
        set_progress_bar(self.progress,unknown_text=label); self.progress.show(); self.cancel_button.show()
        self._set_enabled(False)
        task.signals.progress.connect(lambda *args:self._progress(*args) if self._task is task and not row["terminal"] else None)
        task.signals.complete.connect(lambda _payload:self._recycle_terminal(row,"complete"))
        task.signals.cancelled.connect(lambda:self._recycle_terminal(row,"cancelled"))
        task.signals.failed.connect(lambda error:self._recycle_terminal(row,"failed",error))
        try:row["pool"].start(task,-1)
        except Exception as error:
            row["start_error"]=str(error)
            if self._task is task and not row["terminal"]:
                self._hold_task_context("Task startup is unconfirmed. Keep this window open until the original task settles. "+str(error)[:400])

    def _new_task_context(self,label):
        state,settings,service=self._recycle_owner
        return {"refs":(state,settings,service,self.pool),"pool":self.pool,
                "scope":self._task_scope(),"finish":state.finish_long_operation,
                "update":state.update_long_operation,"request_cancel":state.request_long_operation_cancel,
                "bookkeeping_finished":False,"admitted":False,"label":label}

    def _task_scope(self):
        return (self._record_scope,self._selected_record_ids(),self._selected_orphan_paths(),
                tuple(self._audit_roots),self.search.text(),self.audit_search.text(),
                self.page,self.audit_page,self.tabs.currentIndex(),
                getattr(self.settings,"ingest_directory",None),getattr(self.settings,"active_library_id",None),
                deepcopy(tuple(getattr(self.settings,key,None) for key in
                    ("library_profiles","recycle_directory","external_write_backup_directory","gallery_page_size"))))

    def _task_context_current(self,row):
        return (all(a is b for a,b in zip(row["refs"],(self.state,self.settings,self.state.recycle,self.pool)))
                and row["scope"]==self._task_scope())

    def _begin_recycle_operation(self,label):
        if self._task is not None or self._recycle_closed or self._recycle_hold or self._recycle_reading_busy or history_dialogs_busy(self):return False,"Original Recycle work is held."
        if not self._recycle_before_effect():return False,"The original request was abandoned."
        row=self._new_task_context(label)
        if not self._task_context_current(row):return False,"The original Recycle source changed."
        started,active=self._recycle_owner[0].begin_long_operation("recycle_bin",label,resource="io")
        if started:
            row["admitted"]=True
            if not self._task_context_current(row):
                self._release_admission(row);self._hold_task_context("The source changed during admission; no file work was submitted.")
                return False,"The original Recycle source changed."
            self._recycle_admission=row
        return started,active

    def _release_admission(self,row=None):
        row=row or self._recycle_admission
        if row is self._recycle_admission:self._recycle_admission=None
        if row is not None and row.get("admitted") and not row["bookkeeping_finished"]:
            row["bookkeeping_finished"]=True
            try:row["finish"]("recycle_bin")
            except Exception as error:
                row["bookkeeping_error"]=str(error);self._recycle_hold=True;self._recycle_cleanup_hold=True
                self.operation_status.setText("Original work ended, but owner cleanup is unconfirmed. Keep this window and its retained evidence.")

    def _hold_task_context(self,message):
        self._recycle_hold=True;self.tabs.setEnabled(False);self.operation_status.setText(message)
        self._update_recycle_actions();self._update_orphan_actions()

    def _recycle_terminal(self,row,terminal,error=""):
        if row["terminal"]:return
        row["terminal"]=terminal;row["outer_error"]=str(error)
        self._recycle_returns.append(row)
        if self._task is not row["task"]:
            row["foreign_task_held"]=True;self._recycle_hold=True;return
        previous=self._recycle_presenting;previous_finishing=self._recycle_finishing
        self._recycle_presenting=row;self._recycle_finishing=True
        try:
            if not self._task_context_current(row) or self._recycle_reading_busy or self._recycle_intent_busy or self._recycle_readers():
                row["presentation_held"]=True
                self._finish_task()
                self._hold_task_context(self._retained_task_notice(row)+" Original source or independent reading changed; no completion action will replay.")
            elif terminal=="complete" and "value" in row["returned"] and not row["known"].get("invalid"):
                row["callback"](row["returned"]["value"])
            elif terminal=="cancelled":self._task_cancelled()
            else:
                self._recycle_hold=True
                diagnostic=("An original operation returned an unverified receipt; further operations are held."
                            if row["known"].get("invalid") else "No actual task return was captured; original evidence is retained.")
                self._task_failed(row["returned"].get("error") or error or diagnostic)
        except Exception as failure:
            row["presentation_error"]=str(failure)
            self._hold_task_context(self._retained_task_notice(row)+" The following display failed; original evidence is retained.")
        finally:
            self._finish_task()
            if self._recycle_active is row:self._recycle_active=None
            self._recycle_presenting=previous;self._recycle_finishing=previous_finishing
            self._notify_background_work_finished()

    def _retained_task_notice(self,row):
        if self._purge_receipts and self._purge_receipts[-1].get("task") is row.get("task"):
            notice=self._purge_receipt_notice()
            if notice:return notice
        count=len(row.get("known",{}).get("records",()))
        return f"Original checked operation receipts retained: {count:,}." if count else "Original task result or diagnostic retained; no changed item is inferred."

    def _progress(self,index,total,name):
        row=self._recycle_active
        update=row["update"] if row is not None else self._recycle_owner[0].update_long_operation
        update("recycle_bin",index,total,name)
        set_progress_bar(self.progress,index,total,detail=name,unit="item")

    def _record_operation_complete(self,result):
        self._finish_task()
        completed=len(result.get("completed",()))
        errors=list(result.get("errors",()))
        prefix="Paused safely • " if result.get("cancelled") else ""
        self.operation_status.setText(prefix+f"Completed items: {completed:,} • Need attention: {len(errors):,}")
        if completed:self.changed.emit()
        self.refresh_records()
        if errors:QMessageBox.warning(self,"Some recycle items need attention","\n".join(errors[:8]))
        self._notify_background_work_finished()

    def _audit_managed_after_reading(self):
        self._audit_roots=self._managed_audit_roots()
        if not self._adopt_recycle_view_change({3:tuple(self._audit_roots)}):return
        if not self._audit_roots:
            QMessageBox.information(self,"No managed locations","Configure an Ingest folder or named image library first."); return
        self._start_audit()

    def _audit_folder_after_reading(self):
        picker=QFileDialog.getExistingDirectory
        selected=self._recycle_dialog_intent(lambda:picker(self,"Choose folder to audit",str(Path.cwd())))
        if selected:
            self._audit_roots=(Path(selected),)
            if self._adopt_recycle_view_change({3:self._audit_roots}):self._start_audit()

    def _start_audit(self):
        if self._task is not None or history_dialogs_busy(self):return
        if not self._recycle_before_effect():return
        excluded=[value for value in (
            getattr(self.settings,"recycle_directory",""),
            getattr(self.settings,"external_write_backup_directory",""),
        ) if str(value or "").strip()]
        auditor=OrphanCompanionAuditor(excluded_roots=excluded)
        label=f"Auditing {len(self._audit_roots):,} folder root(s) without writing"
        started,active=self._begin_recycle_operation(label)
        if not started:show_operation_in_progress(self,active); return
        roots=tuple(self._audit_roots)
        def work(progress,should_cancel):
            return auditor.scan(roots,progress=progress,should_cancel=should_cancel)
        self._start_task(label,work,self._audit_complete)

    def _audit_complete(self,report):
        self._finish_task(); self._audit_report=report; self.audit_page=0; self.render_audit()
        held=len(report.items)-len(report.actionable)
        suffix=" • bounded scan limit reached" if report.truncated else ""
        self.operation_status.setText(
            f"Report ready • Verified orphans eligible for Recycle: {len(report.actionable):,} • Ambiguous or protected items held: {held:,}{suffix}"
        )

    def _audit_items(self):
        if self._audit_report is None:return ()
        needle=self.audit_search.text().strip().casefold()
        return tuple(item for item in self._audit_report.items if not needle or needle in " ".join((
            str(item.path),item.classification,item.explanation,
        )).casefold())

    def render_audit(self):
        items=self._audit_items(); size=self._page_size(); pages=max(1,(len(items)+size-1)//size)
        self.audit_page=max(0,min(self.audit_page,pages-1)); visible=items[self.audit_page*size:(self.audit_page+1)*size]
        self.audit_table.setRowCount(len(visible))
        labels={
            "image_missing_or_moved":"Image missing or moved externally",
            "shared_supported_stem":"Another supported image shares the stem",
            "unsupported_image_present":"Unsupported image present",
            "case_or_normalization_mismatch":"Case or name-normalization mismatch",
            "unavailable_placeholder":"Unavailable placeholder",
            "app_managed_excluded":"App-owned backup or recovery area",
        }
        for row,item in enumerate(visible):
            values=(item.path.name,labels.get(item.classification,item.classification),str(item.path.parent),item.explanation)
            for column,value in enumerate(values):
                cell=QTableWidgetItem(value); cell.setToolTip(str(item.path)+"\n"+item.explanation)
                if column==0:
                    cell.setData(Qt.UserRole,str(item.path)); cell.setData(Qt.UserRole+1,item.actionable)
                if not item.actionable:cell.setFlags(cell.flags()&~Qt.ItemIsSelectable)
                self.audit_table.setItem(row,column,cell)
        report=self._audit_report
        errors=len(report.errors) if report is not None else 0
        self.audit_status.setText(
            f"Report items: {len(items):,} • Files scanned: {getattr(report,'files_scanned',0):,} • Folders: {getattr(report,'directories_scanned',0):,} • Read errors: {errors:,}. The report made no changes."
        )
        self.audit_page_label.setText(f"Page {self.audit_page+1} of {pages}" if items else "No report items")
        self.audit_previous.setEnabled(self.audit_page>0); self.audit_next.setEnabled(self.audit_page+1<pages)
        self._update_orphan_actions()

    def _reset_audit_page_after_reading(self):
        self.audit_page=0
        if self._adopt_recycle_view_change({7:0}):self.render_audit()

    def _change_audit_page_after_reading(self,direction):
        self.audit_page=max(0,self.audit_page+int(direction))
        if self._adopt_recycle_view_change({7:self.audit_page}):self.render_audit()

    def _update_orphan_actions(self):
        self.recycle_orphans_button.setEnabled(bool(self._selected_orphan_paths()) and self._task is None and not history_dialogs_busy(self) and not self._recycle_hold)

    def _recycle_selected_orphans_after_reading(self):
        if self._task is not None or history_dialogs_busy(self):return
        paths=self._selected_orphan_paths()
        if not paths:return
        detail="\n".join(str(path) for path in paths)
        if not self._confirm_exact(
            "Move Verified Orphan Companions to Recycle Bin",
            f"Move exactly {len(paths):,} selected verified orphan companion(s) to Recycle Bin?\n\nNo file will be permanently deleted. Each move keeps its original path and can be restored.",
            detail,"Move to Recycle Bin",
        ):return
        label=f"Moving {len(paths):,} verified orphan companion(s) to Recycle Bin"
        started,active=self._begin_recycle_operation(label)
        if not started:show_operation_in_progress(self,active); return
        known={"kind":"orphan","raw":[],"records":[],"invalid":False}
        service=self._recycle_owner[2]
        preview_orphan=service.preview_recycle
        apply_orphan=service.apply_recycle
        def work(progress,should_cancel):
            completed=[]; errors=[]; cancelled=False
            for index,path in enumerate(paths,1):
                if should_cancel():cancelled=True; break
                try:
                    plan=preview_orphan(path,source_root=path.parent,kind="orphan",should_cancel=should_cancel)
                    if not plan.ready:raise ValueError("; ".join(plan.errors))
                    value=apply_orphan(plan,reason="move verified orphan companion to Recycle Bin",should_cancel=should_cancel)
                    self._retain_recycle_return(known,str(path),value,"active",original_path=path)
                    completed.append(str(path))
                except InterruptedError:cancelled=True; break
                except Exception as error:errors.append(f"{path.name}: {error}")
                if known["invalid"]:break
                progress(index,len(paths),path.name)
            return {"completed":completed,"errors":errors,"cancelled":cancelled,"kind":"orphan"}
        self._start_task(label,work,self._orphan_move_complete,known=known)

    def _orphan_move_complete(self,result):
        moved={Path(value) for value in result.get("completed",())}
        self._finish_task()
        if self._audit_report is not None and moved:
            self._audit_report=type(self._audit_report)(
                tuple(item for item in self._audit_report.items if item.path not in moved),
                self._audit_report.files_scanned,self._audit_report.directories_scanned,
                self._audit_report.truncated,self._audit_report.errors,
            )
        self.render_audit(); self.refresh_records()
        if moved:self.changed.emit()
        errors=list(result.get("errors",()))
        self.operation_status.setText(
            ("Paused safely • " if result.get("cancelled") else "")+
            f"Moved {len(moved):,} verified orphan(s) • {len(errors):,} need attention"
        )
        if errors:QMessageBox.warning(self,"Some orphan companions need attention","\n".join(errors[:8]))

    def _set_enabled(self,enabled):
        self.tabs.setEnabled(enabled and not self._recycle_hold); self._update_recycle_actions(); self._update_orphan_actions()
        self._sync_evidence_controls()

    def cancel_work(self):
        if self._task is None or self._recycle_reading_busy or self._recycle_intent_busy or self._recycle_modal_busy:return
        before=self._recycle_context()
        if not self._finish_recycle_reading():return
        if not self._recycle_context_current(before):self._abandon_recycle_request();return
        self._request_recycle_cancel()

    def _request_recycle_cancel(self):
        row=self._recycle_active
        if row is None or row.get("task") is not self._task or row["cancel_attempted"]:return
        row["cancel_attempted"]=True
        errors=[]
        try:row["request_cancel"]("recycle_bin")
        except Exception as error:errors.append(str(error))
        try:row["task"].cancel();row["cancel_requested"]=True
        except Exception as error:errors.append(str(error))
        if errors:
            row["cancel_error"]="; ".join(errors);self._recycle_hold=True
            self.cancel_button.setEnabled(False)
            self.cancel_button.setText("Stop Requested" if row.get("cancel_requested") else "Stop Needs Attention")
            self.operation_status.setText("The original stop or owner notification needs attention; work remains owned. "+row["cancel_error"][:400]);return
        self.cancel_button.setText("Cancelling…"); self.cancel_button.setEnabled(False)

    def _finish_task(self):
        row=self._recycle_presenting or self._recycle_active
        if row is not None:
            self._release_admission(row)
            if self._task is row.get("task"):self._task=None
            elif self._task is not None:return
        else:
            self._recycle_owner[0].finish_long_operation("recycle_bin");self._task=None
        self.progress.hide(); self.cancel_button.hide(); self.cancel_button.setText("Cancel Safely"); self.cancel_button.setEnabled(True)
        self.tabs.setEnabled(not self._recycle_hold); self._update_recycle_actions(); self._update_orphan_actions()
        self._sync_evidence_controls()

    def _task_cancelled(self):
        purge=bool(self._purge_receipts and self._purge_receipts[-1].get("task") is self._task and self._task is not None)
        notice=self._purge_receipt_notice() if purge else ""
        if purge:self._purge_receipt_hold=True
        label=self._operation_kind; self._finish_task(); self.operation_status.setText(f"{label} cancelled safely; no uncommitted file change was kept.")
        if purge:self.operation_status.setText(notice or "The original permanent-delete outcome needs review; further deletion is held.")
        elif self._recycle_presenting is not None:
            self.operation_status.setText(self._retained_task_notice(self._recycle_presenting)+" The task stopped; inspect original outcomes before continuing.")
        self.refresh_records()
        self._notify_background_work_finished()

    def _task_failed(self,message):
        purge=bool(self._purge_receipts and self._purge_receipts[-1].get("task") is self._task and self._task is not None)
        notice=self._purge_receipt_notice() if purge else ""
        if purge:self._purge_receipt_hold=True
        label=self._operation_kind; self._finish_task(); self.operation_status.setText(f"{label} needs attention")
        if purge:self.operation_status.setText((notice+" Further deletion is held.") if notice else "The original permanent-delete outcome needs review; further deletion is held.")
        elif self._recycle_presenting is not None:
            self.operation_status.setText(self._retained_task_notice(self._recycle_presenting)+" The task needs attention.")
        self.refresh_records(); QMessageBox.warning(self,"Recycle operation needs attention",message)
        self._notify_background_work_finished()

    def reject(self):
        self.done(QDialog.Rejected)

    def accept(self):
        self.done(QDialog.Accepted)

    def done(self,result):
        if self._recycle_closed or self._recycle_reading_busy or self._recycle_finishing or self._recycle_intent_busy or self._recycle_modal_busy:return
        if self._recycle_cleanup_hold:
            self.operation_status.setText("Original owner cleanup is unconfirmed. Retain this window and its evidence; no cleanup will retry automatically.");return
        before=(self.state,self.settings,self.state.recycle,self.pool,self._task_scope())
        if not self._finish_recycle_reading():return
        after=(self.state,self.settings,self.state.recycle,self.pool,self._task_scope())
        if not all(a is b for a,b in zip(before[:4],after[:4])) or before[4]!=after[4]:
            self._close_after_work=False;self._recycle_pending_result=None
            self.operation_status.setText("The source or choices changed during reading. Choose Close again; the old return will not replay.");return
        if close_history_dialogs(self) or self._task is not None:
            self._recycle_pending_result=result;self._close_after_work=True
            self._recycle_close_readers=self._recycle_reading_windows()
            self._recycle_close_context=after
            self._request_recycle_cancel();return
        self._recycle_closed=True
        QDialog.done(self,result)

    def closeEvent(self,event):
        event.ignore();self.reject()

    def _recycle_reading_windows(self):
        from shiboken6 import isValid
        return tuple(child for child in self.findChildren(QDialog) if isValid(child) and
            (child.property("collectigenLearningLibraryOwner") or child.property("collectigenLearningSearchOwner")))

    def _recycle_readers(self):
        return tuple(child for child in self._recycle_reading_windows() if child.isVisible())

    def _finish_recycle_reading(self):
        if self._recycle_reading_busy:return False
        from .learning_help_search import close_learning_libraries
        before=self._recycle_reading_windows();self._recycle_reading_busy=True
        try:
            try:ready=bool(close_learning_libraries(self)) and not any(c not in before for c in self._recycle_reading_windows())
            except Exception:ready=False
        finally:self._recycle_reading_busy=False
        if not ready:
            self._close_after_work=False;self._recycle_pending_result=None
            self.operation_status.setText("Finish or save independent reading, then deliberately choose the action again. Closing a reader will not replay it.")
        return ready

    def _notify_background_work_finished(self):
        self._update_recycle_actions();self._update_orphan_actions()
        if self._recycle_finishing or self._recycle_reading_busy or self._recycle_closed:return
        if self._recycle_cleanup_hold:return
        if self._close_after_work and self._task is None and not history_dialogs_busy(self):
            self._close_after_work=False
            result=self._recycle_pending_result;self._recycle_pending_result=None
            before=getattr(self,"_recycle_close_context",None)
            after=(self.state,self.settings,self.state.recycle,self.pool,self._task_scope())
            if (before is None or not all(a is b for a,b in zip(before[:4],after[:4])) or before[4]!=after[4]
                    or self._recycle_readers() or any(c not in self._recycle_close_readers for c in self._recycle_reading_windows())):
                self.operation_status.setText("Original work settled. Review retained evidence and choose Close again; the earlier return was abandoned.");return
            self.done(QDialog.Rejected if result is None else result)

    def _recycle_context(self):
        refs=(self.state,self.settings,getattr(self.state,"recycle",None),self.pool,self._task,
              self._audit_report,LibraryDestinationDialog,QFileDialog,self.parentWidget())
        def key(value):return (getattr(value,"__self__",None),getattr(value,"__func__",value))
        callbacks=tuple(key(getattr(owner,name,None)) for owner,names in (
            (self,("_confirm_exact","_confirm_route")),
            (self.settings,("library_registry",)),
            (self.state,("begin_long_operation","finish_long_operation","update_long_operation","request_long_operation_cancel")),
            (self._recycle_owner[2],("page","validate_root","record","preview_purge","apply_purge","preview_history","preview_route","restore","route","preview_recycle","apply_recycle")),
        ) for name in names)
        callbacks+=(key(QFileDialog.getExistingDirectory),key(open_recycle_history),key(OrphanCompanionAuditor))
        return refs,deepcopy(self._task_scope()),callbacks

    def _recycle_selected_records(self):
        if not self._recycle_before_effect():return ()
        context=self._recycle_context();reader=self._recycle_owner[2].record;records=[]
        for identity in self._selected_record_ids():
            value=reader(identity)
            if not self._recycle_context_current(context) or self._new_recycle_reading(self._recycle_intent_readers):
                self._abandon_recycle_request();return ()
            records.append(value)
        return tuple(records)

    def _recycle_context_current(self,context):
        try:
            now=self._recycle_context()
            return all(a is b for a,b in zip(context[0],now[0])) and context[1:]==now[1:]
        except Exception:return False

    def _recycle_owner_current(self):
        return (self.state is self._recycle_owner[0] and self.settings is self._recycle_owner[1]
                and getattr(self.state,"recycle",None) is self._recycle_owner[2])

    def _abandon_recycle_request(self,message=None):
        self._close_after_work=False;self._recycle_pending_result=None
        self.search_timer.stop()
        if not self._recycle_owner_current():
            self._hold_task_context("The original Recycle source changed. Retain original evidence and close/reopen the intended review.")
        else:self.operation_status.setText(message or "The source, choices or reading changed. Review them and choose the action again; the earlier request will not replay.")

    def _new_recycle_reading(self,before):
        return bool(self._recycle_readers()) or any(c not in before for c in self._recycle_reading_windows())

    def _recycle_intent(self,action):
        if (self._recycle_closed or self._recycle_hold or self._recycle_cleanup_hold or self._task is not None
                or self._recycle_intent_busy or self._recycle_modal_busy or self._recycle_reading_busy or self._recycle_finishing
                or history_dialogs_busy(self)):return
        if not self._recycle_owner_current():self._abandon_recycle_request();return
        context=self._recycle_context();self._recycle_intent_busy=True
        try:
            if not self._finish_recycle_reading():return
            if not self._recycle_context_current(context):self._abandon_recycle_request();return
            self._recycle_intent_context=context;self._recycle_intent_readers=self._recycle_reading_windows()
            return action()
        except Exception as error:
            self._recycle_action_errors.append(str(error))
            self._abandon_recycle_request("The requested review could not finish. Original evidence and choices are retained; choose the action again. "+str(error)[:400])
        finally:
            self._recycle_intent_busy=False;self._recycle_intent_context=None

    def _recycle_before_effect(self):
        if self._recycle_closed or self._recycle_hold or self._recycle_cleanup_hold or self._recycle_reading_busy or self._recycle_modal_busy:return False
        if not self._recycle_owner_current():self._abandon_recycle_request();return False
        if self._recycle_intent_busy:
            if (self._recycle_intent_context is None or not self._recycle_context_current(self._recycle_intent_context)
                    or self._new_recycle_reading(self._recycle_intent_readers)):
                self._abandon_recycle_request();return False
            return True
        if self._recycle_presenting is not None and not self._task_context_current(self._recycle_presenting):
            self._abandon_recycle_request();return False
        context=self._recycle_context()
        if not self._finish_recycle_reading():return False
        if not self._recycle_context_current(context):self._abandon_recycle_request();return False
        return True

    def _recycle_dialog_intent(self,action,refused=None):
        if self._recycle_modal_busy or not self._recycle_before_effect():return refused
        context=self._recycle_context();readers=self._recycle_reading_windows();self._recycle_modal_busy=True
        try:
            value=action()
            if not self._recycle_context_current(context) or self._new_recycle_reading(readers):
                self._abandon_recycle_request();return refused
            return value
        except Exception as error:
            self._recycle_action_errors.append(str(error));self._abandon_recycle_request("The review or picker failed. Changes made there are retained; review the current source before choosing again. "+str(error)[:400]);return refused
        finally:self._recycle_modal_busy=False

    def _recycle_followup_view(self,action):
        row=self._recycle_presenting
        if (row is None or self._recycle_closed or self._recycle_hold or self._recycle_cleanup_hold
                or self._task is not None or self._recycle_intent_busy or self._recycle_modal_busy
                or self._recycle_reading_busy or self._recycle_readers() or not self._task_context_current(row)):
            if row is not None:row["followup_abandoned"]=True
            return
        context=self._recycle_context();self._recycle_intent_busy=True
        try:
            self._recycle_intent_context=context;self._recycle_intent_readers=self._recycle_reading_windows()
            return action()
        finally:self._recycle_intent_busy=False;self._recycle_intent_context=None

    def _adopt_recycle_view_change(self,changes):
        context=self._recycle_intent_context
        if context is None:return False
        now=self._recycle_context()
        if (not all(a is b for a,b in zip(context[0],now[0])) or context[2]!=now[2]
                or any(old!=new for index,(old,new) in enumerate(zip(context[1],now[1])) if index not in changes)
                or any(now[1][index]!=value for index,value in changes.items())):
            self._abandon_recycle_request();return False
        self._recycle_intent_context=now;return True

    def _open_reviewed_recycle_history(self,records,action,destination,profile,previews):
        if not self._recycle_before_effect():return
        origin={"context":self._recycle_context(),"readers":self._recycle_reading_windows(),"dialog":None}
        dialog=open_recycle_history(self,tuple(record.id for record in records),action=action,
            destination=destination,destination_profile=profile,initial_previews=previews,
            on_outcomes=lambda outcomes:self._receive_recycle_history(origin,outcomes))
        origin["dialog"]=dialog
        dialog.busyChanged.connect(lambda busy:self._recycle_history_busy(origin,busy))
        if (not self._recycle_context_current(origin["context"])
                or self._new_recycle_reading(origin["readers"])):
            self._abandon_recycle_request("History opened for the original source. Review its retained evidence; the changed parent request will not continue.")
            return
        self._history_busy_changed(history_dialogs_busy(self))

    def _recycle_history_busy(self,origin,busy):
        refs=origin["context"][0]
        if (not self._recycle_closed and all(a is b for a,b in zip(refs[:4],
                (self.state,self.settings,getattr(self.state,"recycle",None),self.pool)))
                and refs[8] is self.parentWidget()):self._history_busy_changed(busy)

    def _receive_recycle_history(self,origin,outcomes):
        row={"origin":origin,"raw_outcomes":outcomes}
        self._recycle_history_returns.append(row)
        try:row["snapshot"]=deepcopy(outcomes)
        except Exception as error:row["snapshot_error"]=str(error)
        if "snapshot" in row:
            if origin.get("last_snapshot") is not None and origin["last_snapshot"]==row["snapshot"]:
                row["duplicate_delivery"]=True;return
            origin["last_snapshot"]=row["snapshot"]
        if (self._recycle_closed or self._recycle_reading_busy or self._recycle_intent_busy or self._recycle_modal_busy
                or not self._recycle_context_current(origin["context"]) or self._new_recycle_reading(origin["readers"])):
            row["presentation_held"]=True
            if not self._recycle_closed:self._abandon_recycle_request("Original History outcomes were retained. Finish reading and review the original source; no handoff will replay.")
            return
        self._recycle_intent_busy=True;self._recycle_intent_context=self._recycle_context()
        self._recycle_intent_readers=self._recycle_reading_windows()
        try:
            self._history_restored_after_reading(outcomes)
            current=self._recycle_context()
            if (not all(a is b for a,b in zip(origin["context"][0][:4],current[0][:4]))
                    or origin["context"][1][9:]!=current[1][9:]
                    or self._new_recycle_reading(origin["readers"])):
                row["presentation_held"]=True;self._abandon_recycle_request("Original History outcomes are retained;the source changed during display. No old action will replay.")
            else:row["presented"]=True
        except Exception as error:
            row["presentation_error"]=str(error);self._abandon_recycle_request("Original History outcomes are retained, but their display failed. No History action will replay.")
        finally:self._recycle_intent_busy=False;self._recycle_intent_context=None

    def _recycle_filter_edited(self,*args):
        self.search_timer.stop()
        if self._recycle_intent_busy:return
        if self._recycle_readers() or self._task is not None or self._recycle_hold:
            self._abandon_recycle_request("The filter request was abandoned. Finish reading or owned work, then edit the filter or choose Refresh explicitly.");return
        self.search_timer.start()

    def eventFilter(self,watched,event):
        if event.type() in (QEvent.MouseButtonPress,QEvent.MouseButtonDblClick,QEvent.KeyPress,QEvent.Wheel):
            if event.type()==QEvent.KeyPress and event.key()==Qt.Key_F1:return super().eventFilter(watched,event)
            if event.type()==QEvent.Wheel and watched is not self.tabs.tabBar():return super().eventFilter(watched,event)
            if self._recycle_readers():
                self._finish_recycle_reading();event.accept();return True
        return super().eventFilter(watched,event)


    def refresh_records(self):
        if self._recycle_finishing:
            return self._recycle_followup_view(self._refresh_records_after_reading)
        return self._recycle_intent(self._refresh_records_after_reading)

    def focus_record_ids(self,record_ids):
        exact=tuple(dict.fromkeys(record_ids))
        if not exact or len(exact)>10000 or any(not isinstance(value,str) or not value for value in exact):
            raise ValueError("Choose exact recorded Recycle items.")
        if self._task is not None or history_dialogs_busy(self):
            raise RuntimeError("Finish the current Recycle operation before changing its exact scope.")
        return self._recycle_intent(lambda:self._focus_record_ids_effect(exact))

    def _focus_record_ids_effect(self,record_ids):
        exact=tuple(dict.fromkeys(record_ids))
        return self._focus_record_ids_after_reading(exact)

    def show_all_records(self):return self._recycle_intent(self._show_all_records_after_reading)
    def _reset_recycle_page(self):return self._recycle_intent(self._reset_recycle_page_after_reading)
    def _change_recycle_page(self,direction):return self._recycle_intent(lambda:self._change_recycle_page_after_reading(direction))
    def _reset_audit_page(self):return self._recycle_intent(self._reset_audit_page_after_reading)
    def _change_audit_page(self,direction):return self._recycle_intent(lambda:self._change_audit_page_after_reading(direction))
    def restore_selected(self):return self._recycle_intent(self._restore_selected_after_reading)
    def route_selected_ingest(self):return self._recycle_intent(self._route_selected_ingest_after_reading)
    def route_selected_library(self):return self._recycle_intent(self._route_selected_library_after_reading)
    def purge_selected(self):return self._recycle_intent(self._purge_selected_after_reading)
    def recycle_selected_orphans(self):return self._recycle_intent(self._recycle_selected_orphans_after_reading)
    def audit_managed(self):return self._recycle_intent(self._audit_managed_after_reading)
    def audit_folder(self):return self._recycle_intent(self._audit_folder_after_reading)
    def _show_recycle_menu(self,position):return self._recycle_intent(lambda:self._show_recycle_menu_after_reading(position))
    def _confirm_exact(self,title,text,detail,accept_label,*,destructive=False,boundary_required=False):
        return self._recycle_dialog_intent(lambda:self._confirm_exact_after_reading(title,text,detail,accept_label,
            destructive=destructive,boundary_required=boundary_required),False)
    def _confirm_route(self,title,plans,destination):
        return self._recycle_dialog_intent(lambda:self._confirm_route_after_reading(title,plans,destination),(False,False))

    def _original_evidence_refs(self):
        return tuple(self._recycle_returns),tuple(self._purge_receipts),tuple(self._recycle_history_returns)

    def _evidence_view_intent(self,action):
        # Inspection deliberately remains available for a stale original owner.
        # It never refreshes, invokes a saved callback or changes source scope.
        if (self._recycle_closed or self._task is not None or history_dialogs_busy(self)
                or self._recycle_intent_busy or self._recycle_modal_busy or self._recycle_reading_busy or self._recycle_finishing):return
        context=self._recycle_context();refs=self._original_evidence_refs()
        self._recycle_intent_busy=True
        try:
            if not self._finish_recycle_reading():return
            if not self._recycle_context_current(context) or any(
                    len(old)!=len(new) or any(a is not b for a,b in zip(old,new))
                    for old,new in zip(refs,self._original_evidence_refs())):
                self.operation_status.setText("The source or retained outcomes changed during reading. Choose Review Original Outcomes again.");return
            readers=self._recycle_reading_windows()
            value=action()
            if not self._recycle_context_current(context) or self._new_recycle_reading(readers):
                self.original_details.hide()
                for control in (self.evidence_previous,self.evidence_next,self.evidence_page_label):control.hide()
                self.operation_status.setText("The source or reading changed during inspection. Original outcomes remain retained; choose Review Original Outcomes again.")
                return
            return value
        except Exception as error:
            self._recycle_action_errors.append(str(error))
            self.operation_status.setText("Original outcomes remain retained, but their inspection could not be displayed. No operation was repeated.")
        finally:self._recycle_intent_busy=False

    def _review_original_outcomes(self):
        return self._evidence_view_intent(self._show_original_outcomes)

    def _show_original_outcomes(self):
        entries=[]
        def record_lines(records):
            for record in records:
                if type(record) is RecycleRecord:
                    entries.append(f"Checked item {record.id}: {record.status}\nOriginal: {record.original_path}\nRecorded location: {record.current_path}\nOperation: {record.routed_operation_id or record.move_operation_id or 'not recorded'}")
        for index,row in enumerate(self._recycle_returns,1):
            known=row.get("known",{});returned=row.get("returned",{})
            entries.append(f"Original task {index}: {row.get('label','Recycle work')}\nTask outcome: {row.get('terminal') or 'not settled'}\nActual task return captured: {'yes' if 'value' in returned else 'no'}\nChecked per-item receipts: {len(known.get('records',()))}\nThese are original outcomes, not a current file check or proof of physical worker drain.")
            record_lines(known.get("records",()))
            for key in ("error",):
                if returned.get(key):entries.append("Original task diagnostic: "+str(returned[key]))
            for key in ("start_error","outer_error","snapshot_error","presentation_error","bookkeeping_error","cancel_error"):
                if row.get(key):entries.append(key.replace('_',' ')+": "+str(row[key]))
            if known.get("invalid"):entries.append("A per-item return was invalid. No complete checked batch is established.")
        for index,row in enumerate(self._purge_receipts,1):
            entries.append(f"Original permanent-delete review {index}\nActual service return captured: {'yes' if 'raw_return' in row else 'no'}\nChecked exact-item receipts: {len(row.get('records',()))}\nA later task error or stop does not undo a checked permanent-delete receipt. An unvalidated return is not proof of deletion.")
            record_lines(row.get("records",()))
            for key in ("error","presentation_error"):
                if row.get(key):entries.append("Original permanent-delete diagnostic: "+str(row[key]))
        for index,row in enumerate(self._recycle_history_returns,1):
            entries.append(f"Original History return {index}\nActual callback captured: yes\nPresentation held: {'yes' if row.get('presentation_held') else 'no'}\nDuplicate delivery: {'yes' if row.get('duplicate_delivery') else 'no'}\nThis is a retained History callback, not a new check or an independent verification of its outcome.")
            snapshot=row.get("snapshot")
            if type(snapshot) in (tuple,list):
                for value in snapshot:
                    status=getattr(value,"status",None)
                    if type(status) is str:
                        entries.append("Reported History status: "+status+"\nPrevious: "+str(getattr(value,"previous_path",None) or 'not recorded')+"\nCurrent: "+str(getattr(value,"current_path",None) or 'not recorded'))
            for key in ("snapshot_error","presentation_error"):
                if row.get(key):entries.append("Original History diagnostic: "+str(row[key]))
        self._original_evidence=tuple(entries) or ("No original outcomes have been retained in this window. Reading this view does not start a check or operation.",)
        self._original_evidence_page=0;self._render_original_evidence()

    def _change_evidence_page(self,direction):
        if not self._original_evidence:return
        def change():
            pages=max(1,(len(self._original_evidence)+49)//50)
            self._original_evidence_page=max(0,min(pages-1,self._original_evidence_page+direction))
            self._render_original_evidence()
        return self._evidence_view_intent(change)

    def _render_original_evidence(self):
        start=self._original_evidence_page*50;pages=max(1,(len(self._original_evidence)+49)//50)
        self.original_details.setPlainText("Original outcomes — read-only\nInspecting these facts repeats no check, preview or operation. These transient outcomes are not a saved backup or current safety assessment.\n\n"+"\n\n".join(self._original_evidence[start:start+50]))
        self.original_details.show()
        self.evidence_page_label.setText(f"Original evidence page {self._original_evidence_page+1} of {pages}")
        for control in (self.evidence_previous,self.evidence_next,self.evidence_page_label):control.show()
        self.evidence_previous.setEnabled(self._original_evidence_page>0);self.evidence_next.setEnabled(self._original_evidence_page+1<pages)
        self.operation_status.setText("Original outcomes are shown. This does not refresh files, repeat an operation or change the current selection.")

    def _sync_evidence_controls(self):
        ready=self._task is None and not history_dialogs_busy(self) and not self._recycle_closed
        self.review_original_button.setEnabled(ready)
        self.review_original_button.setToolTip("Inspect retained outcomes from this window without checking or changing files." if ready else
            "Wait for the original Recycle or History task to settle before inspecting its outcomes.")
        pages=max(1,(len(self._original_evidence)+49)//50)
        self.evidence_previous.setEnabled(ready and self._original_evidence_page>0)
        self.evidence_next.setEnabled(ready and self._original_evidence_page+1<pages)
