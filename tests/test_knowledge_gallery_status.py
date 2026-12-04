from types import SimpleNamespace


class ImmediatePool:
    @staticmethod
    def start(task):
        task.run()


class QueuedPool:
    def __init__(self):self.tasks=[]
    def start(self,task):self.tasks.append(task)


def test_inline_gallery_compacts_non_result_states_and_restores_examples(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    from qt_app.gallery import EmbeddedGallery
    app=QApplication.instance() or QApplication([])
    gallery=EmbeddedGallery(compact_empty=True,page_size=1,card_width=136)
    gallery.resize(700,400); gallery.show()
    try:
        for update,expected in (
            (lambda:gallery.set_loading("Exact Tag examples"),"Loading matching images"),
            (lambda:gallery.set_unavailable(context="Exact Tag examples"),"Open a library"),
            (lambda:gallery.set_error("Synthetic query failure","Exact Tag examples"),"could not be loaded"),
            (lambda:gallery.set_paths((),context="Exact Tag examples"),"No matching images"),
        ):
            update(); app.processEvents()
            assert expected in gallery.status.text()
            assert gallery.status.isVisible() and gallery.context_label.isVisible()
            assert gallery.scroll.isHidden() and gallery.open_dataset.isHidden()
            assert gallery.more.isHidden() and gallery.minimumSizeHint().height()<120
        paths=(tmp_path/"first.png",tmp_path/"second.png")
        gallery.resize(920,400); app.processEvents()
        gallery.set_paths(paths,context="Exact Tag examples"); app.processEvents()
        assert gallery.scroll.isVisible() and gallery.open_dataset.isVisible()
        assert gallery.open_dataset.isEnabled() and gallery.more.isVisible()
        assert gallery.visible_paths()==paths[:1]
        assert gallery.card_grid._columns==gallery._columns()
        gallery.resize(480,400); app.processEvents()
        assert gallery.card_grid._columns==gallery._columns()
        gallery.show_more(); app.processEvents()
        assert gallery.visible_paths()==paths and gallery.more.isHidden()
        gallery.set_loading("New Tag examples"); app.processEvents()
        assert gallery.scroll.isHidden() and gallery.cards=={}
    finally:
        gallery.close(); app.processEvents()


def test_compact_context_gallery_status_is_bounded_cached_and_keeps_active_border(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    from core import ImageWorkflowState
    from qt_app.gallery import CompactGalleryStatusController,EmbeddedGallery,set_content_safety_policy

    app=QApplication.instance() or QApplication([]); set_content_safety_policy(None)
    paths=[tmp_path/f"image-{index}.png" for index in range(3)]
    calls=[]
    def assess(path):
        calls.append(path)
        color=("red","yellow","green")[int(path.stem.rsplit("-",1)[1])]
        return ImageWorkflowState("test",color,"Test state",f"{color} Image Knowledge",75,color=="green")

    controller=CompactGalleryStatusController(assess,pool=ImmediatePool())
    gallery=EmbeddedGallery(page_size=2,card_width=136)
    gallery.visible_paths_changed.connect(controller.request); controller.updated.connect(gallery.refresh_cards)
    gallery.set_paths(paths,total_count=3,configure=controller.configure); app.processEvents()
    try:
        assert calls==paths[:2]
        assert [card.visual_status for card in gallery.cards.values()]==["red","yellow"]
        assert all(card._compact_mode for card in gallery.cards.values())
        first=gallery.cards[str(paths[0])]; first.set_content_rating("explicit"); controller.configure(paths[0],first)
        assert not first.rating_label.isVisible() and "Sensitivity: Explicit" in first.toolTip()

        gallery._choose(str(paths[0])); app.processEvents()
        assert first.property("selected") is True
        assert first.status_frame.property("visualStatus")=="red"

        gallery.show_more(); app.processEvents()
        assert calls==paths
        assert [card.visual_status for card in gallery.cards.values()]==["red","yellow","green"]
        controller.request(gallery.visible_paths()); assert calls==paths
        controller.request(gallery.visible_paths(),force=True); assert calls==paths+paths
    finally:
        gallery.close(); app.processEvents()


def test_embedded_gallery_retires_old_cards_and_loading_label_immediately(
    monkeypatch,tmp_path,
):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    from qt_app.gallery import EmbeddedGallery,set_content_safety_policy

    app=QApplication.instance() or QApplication([]); set_content_safety_policy(None)
    first=tmp_path/"first.png"; second=tmp_path/"second.png"
    gallery=EmbeddedGallery(page_size=2,card_width=136); gallery.resize(900,420)
    gallery.show(); gallery.set_paths((first,),context="First examples"); app.processEvents()
    try:
        retired_card=gallery.cards[str(first)]
        assert retired_card.isVisible()

        gallery.set_loading("Second examples")
        loading=gallery.card_grid._empty_widget

        assert not retired_card.isVisible()
        assert not retired_card.isEnabled()
        assert retired_card.parentWidget() is gallery.card_grid
        assert loading is not None
        app.processEvents()
        assert loading.isVisible()

        gallery.set_paths((second,),total_count=1,context="Second examples")
        current=gallery.cards[str(second)]

        assert not loading.isVisible()
        assert not loading.isEnabled()
        assert loading.parentWidget() is gallery.card_grid
        app.processEvents()
        assert current.isVisible()
        assert gallery.status.text()=="1 matching image"
        assert set(gallery.cards)=={str(second)}
    finally:
        gallery.close(); app.processEvents()


def test_embedded_gallery_show_more_retains_cards_and_queues_only_new_thumbnails(
    monkeypatch,tmp_path,
):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    from qt_app.gallery import EmbeddedGallery,set_content_safety_policy

    app=QApplication.instance() or QApplication([]); set_content_safety_policy(None)
    paths=[tmp_path/f"image-{index}.png" for index in range(3)]
    gallery=EmbeddedGallery(page_size=2,card_width=136); gallery.resize(900,420)
    gallery.card_grid.pool=QueuedPool(); gallery.show()
    try:
        gallery.set_paths(paths,total_count=3,context="Examples")
        initial_cards={str(path):gallery.cards[str(path)] for path in paths[:2]}
        initial_tasks=tuple(gallery.card_grid.pool.tasks)

        gallery.show_more(); app.processEvents()

        assert gallery.cards[str(paths[0])] is initial_cards[str(paths[0])]
        assert gallery.cards[str(paths[1])] is initial_cards[str(paths[1])]
        assert len(gallery.card_grid.pool.tasks)==len(initial_tasks)+1
        assert gallery.card_grid.pool.tasks[-1].path==paths[2]
        assert gallery.card_grid.generation==initial_tasks[0].generation
    finally:
        gallery.close(); app.processEvents()


def test_compact_gallery_status_discards_superseded_background_result(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    from core import ImageWorkflowState
    from qt_app.gallery import CompactGalleryStatusController,ImageCard

    app=QApplication.instance() or QApplication([]); path=tmp_path/"changed.png"; pool=QueuedPool(); calls=[]
    def assess(_path):
        calls.append(_path); color="red" if len(calls)==1 else "green"
        return ImageWorkflowState("test",color,"Test state",f"{color} result",75,color=="green")
    controller=CompactGalleryStatusController(assess,pool=pool); card=ImageCard(path)
    controller.updated.connect(lambda _paths:controller.configure(path,card)); controller.configure(path,card)
    try:
        controller.request((path,)); controller.request((path,),force=True)
        assert len(pool.tasks)==1 and card.visual_status=="neutral"
        pool.tasks.pop(0).run(); app.processEvents()
        assert len(pool.tasks)==1 and card.visual_status=="neutral"
        pool.tasks.pop(0).run(); app.processEvents()
        assert card.visual_status=="green" and calls==[path,path]
    finally:
        card.close(); app.processEvents()


def test_knowledge_tag_and_category_galleries_share_compact_status_controller(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    from core import EventBus,ImageWorkflowState,TagDatabase
    import qt_app.knowledge_page as knowledge_module

    app=QApplication.instance() or QApplication([])
    monkeypatch.setattr(knowledge_module,"CATEGORIES_PATH",tmp_path/"categories.json")
    monkeypatch.setattr(knowledge_module,"PATTERNS_PATH",tmp_path/"patterns.json")
    monkeypatch.setattr(knowledge_module,"USER_DATA_DIR",tmp_path/"user")
    monkeypatch.setattr(knowledge_module.QThreadPool,"globalInstance",staticmethod(lambda:ImmediatePool()))
    image=tmp_path/"example.png"
    class Index:
        @staticmethod
        def all_records():return [SimpleNamespace(path=str(image),tags=["screenshot"])]

    knowledge=TagDatabase(tmp_path/"tags.json"); record=knowledge.add_known_tag("screenshot",category="image"); knowledge.save()
    state=SimpleNamespace(
        knowledge=knowledge,dataset=SimpleNamespace(index=Index()),events=EventBus(),
        settings=SimpleNamespace(ignored_plain_language_sentences=()),
    )
    page=knowledge_module.KnowledgePage(state); page._ensure_tag_editor(); page.show(); app.processEvents()
    try:
        page.gallery_status.assessor=lambda _path:ImageWorkflowState(
            "reviewed","green","Image Knowledge complete","Shared cached status",80,True,
        )
        page.gallery_status.pool=ImmediatePool(); page.gallery_status.invalidate()
        page._load_tag_examples(record); app.processEvents()
        tag_card=page.tag_gallery.cards[str(image)]
        assert tag_card._compact_mode and tag_card.visual_status=="green"
        assert not tag_card.rating_label.isVisible()

        workspace=page.category_workspace; workspace.selected_key=("tag",record.id); workspace._show_details(workspace.selected_key); app.processEvents()
        category_card=workspace.gallery.cards[str(image)]
        assert category_card._compact_mode and category_card.visual_status=="green"
        assert not category_card.rating_label.isVisible()

        page.gallery_status.assessor=lambda _path:ImageWorkflowState(
            "review","yellow","Needs fact review","Refreshed after editing",70,False,
        )
        page.refresh_visible_gallery_statuses(); app.processEvents()
        assert page.tag_gallery.cards[str(image)].visual_status=="yellow"
        assert workspace.gallery.cards[str(image)].visual_status=="yellow"

        completed_at="2026-07-30T12:00:00+00:00"
        page.gallery_status.assessor=lambda _path:ImageWorkflowState(
            "review","yellow","Needs fact review","AI history refreshed",70,False,
            last_sdxl_ai_scan=completed_at,
        )
        state.events.publish(
            "image_data_changed",
            images=(str(image),str(tmp_path/"not-visible.png")),
            source="batch_ai",
        )
        app.processEvents()
        assert "SDXL Tags: history not loaded" not in tag_card.knowledge_badge.toolTip()
        assert "SDXL Tags: history not loaded" not in category_card.knowledge_badge.toolTip()
        assert "SDXL Tags: 2026-07-30" in tag_card.knowledge_badge.toolTip()

        tag_reloads=[]; category_reloads=[]
        page.current_tag_id=record.id
        page._load_tag_examples=lambda current:tag_reloads.append(current.id)
        workspace.refresh_examples=lambda:category_reloads.append(
            workspace._gallery_context_key
        )
        state.events.publish(
            "image_data_changed",image=str(image),
            source="universal_editor",evidence_changed=True,
        )
        assert tag_reloads==[record.id]
        assert category_reloads==[("tag",record.id)]
    finally:
        page.close(); app.processEvents()


def test_unprepared_card_omits_repeated_review_caption_but_keeps_blockers(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    from qt_app.gallery import ImageCard

    app=QApplication.instance() or QApplication([])
    from PySide6.QtWidgets import QWidget
    window=QWidget(); window.resize(1920,1080)
    card=ImageCard(tmp_path/"synthetic.png",parent=window)
    window.show(); app.processEvents()
    try:
        card.set_compact_mode(True,review_implied=True)
        card.set_visual_status("orange","Specific pending finding")
        assert card.status_label.isHidden()
        assert "Specific pending finding" in card.toolTip()
        assert "Needs review" in card.accessibleName()
        card.set_ai_scan_history()
        assert card.status_label.isHidden()
        card.set_visual_status("red","Blocked finding")
        assert not card.status_label.isHidden()
        card.set_visual_status("orange","Specific pending finding")
        card.set_compact_mode(True)
        assert not card.status_label.isHidden()
    finally:
        card.close()
        app.processEvents()


def test_td_badge_prioritizes_problem_review_and_saved_coverage(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    from core.image_workflow_state import ImageKnowledgeCoverage
    from qt_app.gallery import ImageCard
    from qt_app.confidence import STATUS_COLORS
    app=QApplication.instance() or QApplication([])
    card=ImageCard(tmp_path/"synthetic.png"); card.show()
    try:
        card.set_compact_mode(True,problem_implied=True)
        card.set_knowledge_coverage(ImageKnowledgeCoverage(True,False,tags_stored=True,descriptions_stored=False))
        badge=card.knowledge_badge
        assert [badge.background_status(i) for i in (0,1)]==["green","empty"]
        app.processEvents()
        pixels=badge.grab().toImage(); ratio=pixels.devicePixelRatio()
        assert pixels.pixelColor(int(12*ratio),int(10*ratio)).name()==STATUS_COLORS["green"]
        assert pixels.pixelColor(int(28*ratio),int(10*ratio)).name()=="#000000"
        card.set_knowledge_coverage(ImageKnowledgeCoverage(True,True,review_pending=True,tags_pending=True,descriptions_pending=True))
        assert [badge.background_status(i) for i in (0,1)]==["yellow","yellow"]
        assert "pending review" in badge.toolTip().lower()
        card.set_visual_status("red","Conflicting saved facts")
        assert [badge.background_status(i) for i in (0,1)]==["yellow","yellow"]
        assert card.status_label.isHidden()
        assert "Conflicting saved facts" in badge.toolTip()
        assert "Problem" in card.accessibleName()
        card.set_ai_scan_history("", "")
        assert badge.background_status(0)=="yellow"
        card.set_visual_status("yellow","Review the findings")
        assert badge.background_status(0)=="yellow"
        card.set_knowledge_coverage(ImageKnowledgeCoverage(False,False,tags_stored=True,descriptions_stored=True))
        assert [badge.background_status(i) for i in (0,1)]==["partial","partial"]
        card.set_visual_status("red","Problem outside the staged gallery")
        card.set_compact_mode(True)
        assert not card.status_label.isHidden()
    finally:
        card.close(); app.processEvents()


def test_pending_tags_empty_descriptions_and_general_problem_are_independent(monkeypatch, tmp_path):
    from dataclasses import replace
    from PySide6.QtWidgets import QApplication
    from core.image_workflow_state import ImageWorkflowState, image_knowledge_coverage
    from qt_app.gallery import ImageCard
    from qt_app.confidence import STATUS_COLORS
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    app = QApplication.instance() or QApplication([])
    card = ImageCard(tmp_path / "synthetic.png")
    card.show()
    try:
        state = ImageWorkflowState(
            "problem", "red", "Image problem", "General image issue", 0, False,
            has_saved_tags=False, has_saved_descriptions=False,
            has_pending_tags=True, has_pending_descriptions=False,
        )
        card.set_visual_status("red", state.detail)
        card.set_knowledge_coverage(image_knowledge_coverage(state))
        badge = card.knowledge_badge
        assert [badge.background_status(i) for i in (0, 1)] == ["yellow", "empty"]
        app.processEvents()
        pixels = badge.grab().toImage(); ratio = pixels.devicePixelRatio()
        assert pixels.pixelColor(int(12*ratio), int(10*ratio)).name() == STATUS_COLORS["yellow"]
        assert pixels.pixelColor(int(28*ratio), int(10*ratio)).name() == "#000000"
        assert card.visual_status == "red" and "General image issue" in badge.toolTip()
        card.set_knowledge_coverage(image_knowledge_coverage(replace(state, issue_codes=("tag_contradiction",))))
        assert [badge.background_status(i) for i in (0, 1)] == ["red", "empty"]
        card.set_knowledge_coverage(image_knowledge_coverage(replace(state, has_pending_tags=False, has_pending_descriptions=True)))
        assert [badge.background_status(i) for i in (0, 1)] == ["empty", "yellow"]
        card.set_knowledge_coverage(image_knowledge_coverage(replace(state, key="review", issue_codes=("typed_boundary_review",), has_pending_tags=None, has_pending_descriptions=None)))
        assert [badge.background_status(i) for i in (0, 1)] == ["partial", "partial"]
    finally:
        card.close(); app.processEvents()
