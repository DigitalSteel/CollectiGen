"""Synthetic 1080p evidence for the integrated Generate and AI Setup surfaces."""
import argparse
import json
import os
from pathlib import Path
import sys
import time

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--continuity-only",action="store_true")
    args=parser.parse_args()
    from tools.test_evidence import claim_output_directory,build_test_evidence
    output=claim_output_directory(args.output)
    os.environ.update(QT_QPA_PLATFORM="offscreen",TAG_MANAGER_UI_TEST="1",
        TAG_MANAGER_UI_TEST_USER_DATA_DIR=str(output/"profile"),
        TAG_MANAGER_UI_TEST_CACHE_DIR=str(output/"cache"))
    import qt_visual_test as visual
    visual.OUTPUT=output
    from PySide6.QtGui import QFont,QFontDatabase
    from PySide6.QtWidgets import QApplication
    from core.background_jobs import BackgroundJobManager
    from core.model_resource_registry import ModelResourceRegistry,inspect_model_resource
    from core.settings import AppSettings
    from core.model_organization import family_destination_template
    from qt_app.pages import SetupPage
    from qt_app.generation_page import GenerationPage
    from qt_app.generation_dialog import GenerationDialog
    from qt_app.model_selector_dialog import ModelSelectorDialog
    from qt_app.model_workspace_dialog import ModelWorkspaceDialog
    from qt_app.theme import APP_STYLESHEET,apply_theme
    from version import VERSION
    app=QApplication.instance() or QApplication([])
    app.setStyle("Fusion"); app.setStyleSheet(APP_STYLESHEET)
    for name in ("segoeui.ttf","segoeuib.ttf"):
        if QFontDatabase.addApplicationFont("C:/Windows/Fonts/"+name)<0:
            raise RuntimeError("Segoe UI is required for supported captures")
    app.setFont(QFont("Segoe UI",10))
    apply_theme(app,"dark")
    views=[]; jobs=BackgroundJobManager()
    settings=AppSettings(ai_models_directory=str(output/"Analysis"))
    registry=ModelResourceRegistry(output/"registry.json")
    def wait(predicate):
        deadline=time.monotonic()+15
        while not predicate() and time.monotonic()<deadline:
            app.processEvents(); time.sleep(.01)
        if not predicate(): raise RuntimeError("Synthetic view did not settle")
    if args.continuity_only:
        from PIL import Image
        from qt_app.generation_workflow import _source_identity
        from qt_app.generation_saved_work_dialog import SavedGenerationWorkDialog
        source=output/"synthetic-source.png"
        Image.new("RGB",(128,128),(40,80,120)).save(source)
        raw=source.read_bytes(); identity=_source_identity((source,))
        original=GenerationDialog(jobs,storage_root=output/"generation",source_identity=identity,
            source_image_bytes=raw,source_current_provider=lambda:identity,
            source_image_provider=lambda:{"bytes":raw,"sha256":identity["collection"][0]["image_sha256"]})
        original.configure_remix(); original.positive.setPlainText("A synthetic recovered scene")
        original.save_to(original._draft_path)
        page=GenerationPage()
        resumed=GenerationDialog(jobs,storage_root=output/"generation")
        resumed.load_from(original._draft_path); page.add_workspace(resumed,label="Recovered Remix",task="remix")
        for theme in ("dark","light"):
            apply_theme(app,theme); page.show()
            views.append(visual.capture(app,page,"reconnect_source_"+theme,1760,900))
        browser=SavedGenerationWorkDialog(jobs,output/"generation","drafts")
        wait(lambda:not browser.has_active_background_work())
        for theme in ("dark","light"):
            apply_theme(app,theme); browser.show()
            views.append(visual.capture(app,browser,"recoverable_drafts_"+theme,1100,650))
        browser.close(); resumed.close(); original.close(); page.close(); jobs.shutdown(); app.processEvents()
        report=dict(build_test_evidence(ROOT,VERSION,Path(__file__)),views=views,
            status="passed" if not any(view["issues"] for view in views) else "needs_layout_review")
        (output/"report.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
        print(json.dumps({"status":report["status"],"views":len(views),
            "issues":{view["name"]:view["issues"] for view in views if view["issues"]}}))
        return 0 if report["status"]=="passed" else 1
    setup=SetupPage(settings)
    setup.show()
    for section,subsection,label in (("libraries_storage","","image_storage"),
        ("ai","sdxl","analysis_setup"),("ai","generation","generation_setup"),
        ("ai","upscale","upscale_setup"),("ai","locations","model_locations")):
        setup.show_section(section,subsection)
        views.append(visual.capture(app,setup,label,1760,900))
    setup.folder_locations.family_destinations.set_destinations(family_destination_template(output/"Models"))
    views.append(visual.capture(app,setup,"family_destinations",1760,900))
    setup.hide()
    page=GenerationPage(); page.show()
    views.append(visual.capture(app,page,"generate_empty",1760,900))
    dialog=GenerationDialog(jobs,registry=registry,storage_root=output/"generation",settings=settings,
        setup_available=True,initial_endpoint="http://127.0.0.1:7901")
    dialog.positive.setPlainText("A synthetic landscape at sunrise")
    page.add_workspace(dialog)
    views.append(visual.capture(app,page,"generate_request",1760,900))
    dialog.tabs.setCurrentIndex(4)
    dialog.manual_connection.click()
    views.append(visual.capture(app,page,"saved_endpoint_disclosed",1760,900))
    dialog.tabs.setCurrentIndex(0)
    dialog.model.setText("Synthetic model")
    dialog.final_width.setValue(4096); dialog.final_height.setValue(4096)
    dialog._show_next_step()
    views.append(visual.capture(app,page,"final_output_blocker",1760,900))
    dialog.final_width.setValue(0); dialog.final_height.setValue(0)
    dialog.size_width.setValue(1536); dialog.size_height.setValue(1024)
    views.append(visual.capture(app,page,"custom_output_size",1760,900))
    apply_theme(app,"light")
    views.append(visual.capture(app,page,"generate_request_light",1760,900))
    apply_theme(app,"dark")
    from io import BytesIO
    from hashlib import sha256
    from PIL import Image, ImageDraw
    from core.generation_masks import create_mask_payload
    from qt_app.generation_mask_dialog import GenerationMaskDialog
    from core.annotation import GenerationInput
    image=Image.new("RGB",(512,512),(30,54,78)); draw=ImageDraw.Draw(image)
    draw.ellipse((160,110,355,320),fill=(245,174,62)); draw.rectangle((0,340,512,512),fill=(50,95,62))
    stream=BytesIO(); image.save(stream,format="PNG"); raw=stream.getvalue(); sha=sha256(raw).hexdigest()
    identity={"collection":[{"image_sha256":sha,"knowledge_sha256":None}]}
    remix=GenerationDialog(jobs,registry=registry,storage_root=output/"generation",settings=settings,
        source_identity=identity,source_current_provider=lambda:identity,
        source_image_provider=lambda:{"bytes":raw,"sha256":sha},source_image_bytes=raw)
    remix.configure_remix(); remix.positive.setPlainText("A synthetic scene with a blue circular sculpture")
    page.add_workspace(remix,label="Remix: synthetic.png",task="remix")
    views.append(visual.capture(app,page,"remix_source",1760,900))
    from core.generation_reference_inputs import read_reference
    reference_path=output/"synthetic_reference.png"
    Image.new("RGB",(128,128),(70,90,130)).save(reference_path)
    remix._additional_references=[read_reference(reference_path)]
    remix.image_task.setCurrentIndex(remix.image_task.findData("reference_image"))
    visual.settle(app)
    remix.source_scroll.verticalScrollBar().setValue(remix.source_scroll.verticalScrollBar().maximum())
    views.append(visual.capture(app,page,"reference_cards",1760,900))
    apply_theme(app,"light")
    views.append(visual.capture(app,page,"reference_cards_light",1760,900))
    apply_theme(app,"dark")
    remix.clear_reference_images()
    remix.image_task.setCurrentIndex(remix.image_task.findData("masked"))
    mask_image=Image.new("L",(512,512)); ImageDraw.Draw(mask_image).ellipse((145,95,370,335),fill=255)
    stream=BytesIO(); mask_image.save(stream,format="PNG"); mask=create_mask_payload(raw,stream.getvalue(),feather_px=8)
    editor=GenerationMaskDialog(raw,initial_mask_png=mask.mask_png,settings=settings); editor.show()
    editor.feather.setValue(8); editor.fit_view()
    editor.source_protection.reveal_temporarily()
    editor.prepare_for_privacy_capture()
    views.append(visual.capture(app,editor,"paint_area",1200,900)); editor.close()
    stages=[s.to_dict() for s in remix.plan.request.stages]
    stages[0]["inputs"].append(GenerationInput(kind="mask",reference="sha256:"+mask.mask_sha256,extras={"mask_payload":mask.to_dict()}).to_dict())
    remix.plan=remix.plan.revise({"stages":stages},source="synthetic fixture"); remix._refresh_from_plan()
    views.append(visual.capture(app,page,"masked_remix",1760,900))
    remix.image_task.setCurrentIndex(remix.image_task.findData("upscale"))
    views.append(visual.capture(app,page,"generative_upscale",1760,900))
    apply_theme(app,"light")
    views.append(visual.capture(app,page,"generative_upscale_light",1760,900))
    apply_theme(app,"dark")
    remix.image_task.setCurrentIndex(remix.image_task.findData("outpaint"))
    views.append(visual.capture(app,page,"expand_canvas",1760,900))
    remix.tabs.setCurrentIndex(1)
    views.append(visual.capture(app,page,"component_controls",1760,900))
    remix.tabs.setCurrentIndex(0)
    from qt_app.video_generation_dialog import VideoGenerationDialog
    video=VideoGenerationDialog(jobs,registry,settings,output/"video_generation")
    page.add_workspace(video,label="New Video",task="video",media_type="video")
    views.append(visual.capture(app,page,"video_request",1760,900))
    video.show_local_setup()
    views.append(visual.capture(app,page,"video_guided_setup",1760,900))
    apply_theme(app,"light")
    views.append(visual.capture(app,page,"video_guided_setup_light",1760,900))
    apply_theme(app,"dark")
    source_path=output/"synthetic_video_source.png"; source_path.write_bytes(raw)
    video.task_choice.setCurrentIndex(video.task_choice.findData("i2v"))
    video.attach_source(source_path); wait(lambda:video._task is None)
    video.prepare_for_privacy_capture()
    views.append(visual.capture(app,page,"video_i2v_protected",1760,900))
    video.video_final_width.setValue(1920); video.video_final_height.setValue(1080)
    video.scroll.ensureWidgetVisible(video.video_final_width)
    views.append(visual.capture(app,page,"video_final_output",1760,900))
    video.open_dependency_pack()
    views.append(visual.capture(app,video._pack_dialog,"video_offline_pack",1200,900))
    video._pack_dialog.close()
    page.hide()
    root=output/"Models"; root.mkdir()
    for index,(role,family) in enumerate((("checkpoint","SDXL"),("lora","SDXL"),("vae","SDXL"),("checkpoint","Anima"),("lora","Flux.1"))):
        header=json.dumps({"w":{"dtype":"F32","shape":[1],"data_offsets":[0,4]}}).encode()
        path=root/f"synthetic-{family}-{role}.safetensors"
        path.write_bytes(len(header).to_bytes(8,"little")+header+index.to_bytes(4,"little"))
        registry.register(inspect_model_resource(path),role=role,family=family,expected_registry=registry.snapshot()[1])
    selector=ModelSelectorDialog(registry,jobs,role="",settings=settings)
    selector.show(); wait(lambda:selector._task is None)
    views.append(visual.capture(app,selector,"family_model_browser",1400,900))
    selector.close()
    identity=next(iter(registry.snapshot()[0]["resources"]))
    models=ModelWorkspaceDialog(registry,jobs,settings=settings,initial_metadata_resource=identity)
    models.show(); wait(lambda:models._task is None and models.tabs.currentIndex()==2)
    views.append(visual.capture(app,models,"selected_hash_metadata",1400,900))
    video._confirm_draft_loss_choice = lambda: "discard"
    for draft in (remix, dialog):
        draft._autosave_draft(closing=True)
        wait(lambda: not draft.has_active_background_work())
    models.close(); video.close(); remix.close(); dialog.close(); page.close(); setup.close(); jobs.shutdown(); app.processEvents()
    report=dict(build_test_evidence(ROOT,VERSION,Path(__file__)),views=views,
        status="passed" if not any(view["issues"] for view in views) else "needs_layout_review")
    (output/"report.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
    print(json.dumps({"status":report["status"],"views":len(views),
        "issues":{view["name"]:view["issues"] for view in views if view["issues"]}}))
    return 0 if report["status"]=="passed" else 1


if __name__=="__main__":
    raise SystemExit(main())
