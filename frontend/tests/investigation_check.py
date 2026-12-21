"""End-to-end checks against the REAL local model; no similarity scores are mocked."""
import io
import json
import os
from pathlib import Path

from PIL import Image, ImageEnhance
from playwright.sync_api import expect, sync_playwright


def main():
    root = Path(__file__).resolve().parents[2]
    output = Path(os.environ.get('ARTGENOME_TEST_OUTPUT', str(root/'reports/visual-search/browser')))
    output.mkdir(parents=True, exist_ok=True)
    url = 'http://127.0.0.1:3010'
    checks = []
    errors = []
    with sync_playwright() as p:
        edge = Path('C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe')
        browser = p.chromium.launch(headless=True, **({'executable_path': str(edge)} if edge.exists() else {}))
        page = browser.new_page(viewport={'width': 1440, 'height': 1050})
        page.on('pageerror', lambda e: errors.append(str(e)))
        status = page.request.get(url+'/api/investigation/status').json()
        assert status['ready'] and status['indexed'] == 600
        cases = page.request.get(url+'/api/investigation/cases').json()['cases']
        assert len(cases) == 120 and all(a['unidentified_artist'] for a in cases)
        checks.append('real_clip_index_and_unidentified_cases')
        page.goto(url, wait_until='networkidle')
        expect(page.get_by_role('heading', name='Une œuvre sans signature.', exact=False)).to_be_visible()
        page.screenshot(path=str(output/'investigation-home.png'))
        page.locator('.case-card').first.click()
        expect(page.locator('.chosen-work')).to_be_visible()
        page.get_by_role('checkbox', name='Références avec artiste renseigné', exact=False).check()
        page.get_by_role('button', name='Rechercher les ressemblances').click()
        expect(page.locator('.visual-match')).to_have_count(12, timeout=60000)
        assert page.locator('.match-image').first.get_attribute('aria-label')
        page.screenshot(path=str(output/'catalog-results.png'))
        checks.append('anonymous_work_to_real_visual_neighbors')
        page.locator('.visual-match').first.get_by_role('button', name='Examiner le rapprochement').click()
        expect(page.get_by_role('dialog')).to_be_visible()
        expect(page.locator('.research-side-by-side img')).to_have_count(2)
        assert 'metmuseum.org' in page.get_by_role('link', name='Vérifier la source au Met').get_attribute('href')
        page.screenshot(path=str(output/'comparison.png'))
        page.keyboard.press('Escape')
        expect(page.get_by_role('dialog')).not_to_be_visible()
        checks.append('side_by_side_source_evidence_and_keyboard_close')
        page.get_by_role('textbox', name='Notes d’investigation').fill('Comparer la composition et vérifier la datation dans les sources.')
        with page.expect_download() as download:
            page.get_by_role('button', name='Exporter le dossier').click()
        download.value.save_as(output/'case.json')
        dossier = json.loads((output/'case.json').read_text(encoding='utf-8'))
        assert len(dossier['matches']) == 12 and dossier['notes'].startswith('Comparer')
        assert all(not a['unidentified_artist'] for a in dossier['matches'])
        assert dossier['query']['object_id'] not in [a['object_id'] for a in dossier['matches']]
        checks.append('dossier_export_notes_and_no_self_match')
        # Send an altered image, not its filename/artist/title. The API encodes actual pixels.
        manifest = [json.loads(line) for line in (root/'data/processed/manifest.jsonl').read_text(encoding='utf-8').splitlines()]
        reference = next(r for r in manifest if r['title'] == 'Dancing Girl')
        with Image.open(root/reference['image_path']) as original:
            image = ImageEnhance.Brightness(original.convert('RGB')).enhance(.9)
            stream = io.BytesIO()
            image.save(stream, format='JPEG', quality=85)
        page.get_by_role('button', name='Importer une image', exact=True).click()
        page.get_by_label('Importer une œuvre', exact=True).set_input_files({'name': 'mystery-image.jpg', 'mimeType': 'image/jpeg', 'buffer': stream.getvalue()})
        expect(page.get_by_alt_text('Œuvre importée à analyser')).to_be_visible()
        page.get_by_role('checkbox', name='Références avec artiste renseigné', exact=False).uncheck()
        page.get_by_role('button', name='Rechercher les ressemblances').click()
        expect(page.locator('.visual-match')).to_have_count(12, timeout=120000)
        expect(page.locator('.visual-match').first).to_contain_text('Dancing Girl')
        page.screenshot(path=str(output/'upload-results.png'))
        checks.append('real_uploaded_pixels_retrieve_expected_reference')
        page.get_by_label('Catégorie des références').select_option('Sculpture')
        page.get_by_role('button', name='Rechercher les ressemblances').click()
        expect(page.locator('.visual-match')).to_have_count(12, timeout=60000)
        assert all('Sculptures' in t for t in page.locator('.match-copy .art-type').all_text_contents())
        checks.append('category_filter_applied_to_visual_search')
        invalid = page.request.post(url+'/api/investigation/upload', data=b'not-an-image', headers={'Content-Type': 'image/jpeg'})
        assert invalid.status == 422
        assert page.request.get(url+'/api/investigation/unknown').status == 404
        assert page.request.post(url+'/api/investigation/search', data={'object_id': 1}, headers={'Origin': 'https://example.com'}).status == 403
        checks.append('invalid_upload_routes_and_origins_rejected')
        page.set_viewport_size({'width': 390, 'height': 844})
        page.evaluate('scrollTo(0,0)')
        assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+1')
        page.screenshot(path=str(output/'mobile-investigation.png'))
        checks.append('mobile_investigation_layout')
        page.get_by_role('link', name='Corpus de référence').click()
        expect(page.locator('.art-card')).to_have_count(24, timeout=30000)
        checks.append('reference_catalog_still_available')
        assert not errors, errors
        browser.close()
    result = {'status': 'passed', 'checks': checks, 'count': len(checks), 'browser_errors': errors}
    (output/'checks.json').write_text(json.dumps(result, indent=2), encoding='utf-8')
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
