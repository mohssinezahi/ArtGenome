"""Browser acceptance checks. Start the production app on port 3010 first.

Requires Playwright: pip install playwright; python -m playwright install chromium
On Windows an installed Edge is used when available. No source data is modified.
"""
import json
import os
from pathlib import Path
from playwright.sync_api import sync_playwright, expect


def main():
    target=os.environ.get('ARTGENOME_TEST_URL','http://127.0.0.1:3010')
    output=Path(os.environ.get('ARTGENOME_TEST_OUTPUT',str(Path(__file__).resolve().parents[2]/'reports/frontend')))
    output.mkdir(parents=True,exist_ok=True)
    checks=[];errors=[]
    with sync_playwright() as p:
        edge=Path('C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe')
        browser=p.chromium.launch(headless=True,**({'executable_path':str(edge)} if edge.exists() else {}))
        context=browser.new_context(viewport={'width':1440,'height':1050})
        page=context.new_page();page.on('pageerror',lambda e:errors.append(str(e)))
        response=page.request.get(target+'/api/artworks')
        assert response.ok
        rows=response.json()['artworks'];assert len(rows)==600
        assert all('image_path' not in a and 'raw_metadata_path' not in a for a in rows)
        checks.append('real_catalog_600_and_no_internal_paths')
        for bad in ('not-an-id','99999999999','%2e%2e%2fpackage.json'):
            assert page.request.get(target+'/api/images/'+bad).status==404
        checks.append('invalid_image_requests_rejected')
        page.goto(target+'/collection',wait_until='networkidle')
        expect(page.locator('.art-card')).to_have_count(24)
        expect(page.get_by_role('heading',name='Explorer les œuvres')).to_be_visible()
        page.wait_for_function('Array.from(document.querySelectorAll(".art-card img")).filter(i=>i.complete&&i.naturalWidth>0).length>4')
        checks.append('gallery_and_local_images')
        page.screenshot(path=str(output/'desktop.png'),full_page=False)
        q=page.get_by_role('textbox',name='Rechercher des œuvres')
        q.fill('Dancing Girl');expect(page.locator('.art-card')).to_have_count(1)
        page.get_by_role('button',name='Voir Dancing Girl',exact=True).click()
        expect(page.get_by_role('dialog')).to_be_visible()
        expect(page.get_by_role('heading',name='Dancing Girl',exact=True)).to_be_visible()
        assert 'metmuseum.org' in page.get_by_role('link',name='Voir au Met').get_attribute('href')
        page.screenshot(path=str(output/'detail.png'))
        page.keyboard.press('Escape');expect(page.get_by_role('dialog')).not_to_be_visible()
        checks.append('search_detail_provenance_and_escape')
        page.get_by_role('button',name='Favori : Dancing Girl',exact=True).click()
        page.reload(wait_until='networkidle')
        page.get_by_role('button',name='Ma collection').click()
        expect(page.locator('.art-card')).to_have_count(1)
        checks.append('favorites_persist_after_reload')
        page.get_by_role('button',name='Favori : Dancing Girl',exact=True).click()
        expect(page.get_by_text('Votre collection commence ici.')).to_be_visible()
        checks.append('favorite_removal_and_empty_state')
        page.get_by_role('navigation').get_by_role('button',name='Explorer',exact=True).click()
        page.get_by_role('button',name='Peintures',exact=False).click()
        expect(page.locator('.category-row>span')).to_have_text('150 résultats')
        page.get_by_role('button',name='Filtres',exact=True).click()
        page.get_by_label('Culture',exact=True).select_option('missing')
        expect(page.locator('.category-row>span')).to_have_text('150 résultats')
        page.get_by_label('Période',exact=True).select_option('modern')
        assert int(page.locator('.category-row>span').inner_text().split()[0])<=150
        page.get_by_role('button',name='Réinitialiser',exact=True).click()
        checks.append('category_culture_period_filters')
        q.fill('no-such-artwork-zzz');expect(page.get_by_text('Aucune œuvre trouvée.')).to_be_visible()
        page.get_by_role('button',name='Effacer la recherche').click()
        checks.append('empty_search_and_reset')
        page.get_by_label('Trier les œuvres').select_option('oldest')
        oldest=min(rows,key=lambda a:a['date_begin'])
        expect(page.locator('.art-card').first).to_contain_text(oldest['title'])
        page.get_by_role('button',name='Page suivante',exact=True).click()
        expect(page.locator('.pagination')).to_contain_text('Page 2 / 25')
        page.get_by_role('button',name='Page précédente',exact=True).click()
        checks.append('date_sorting_and_pagination')
        for i in range(3):page.locator('.art-card').nth(i).get_by_role('button',name='Comparer :').click()
        page.locator('.art-card').nth(3).get_by_role('button',name='Comparer :').click()
        expect(page.get_by_role('status')).to_contain_text('trois œuvres')
        page.get_by_role('button',name='Fermer la notification').click()
        page.locator('.compare-tray').get_by_role('button',name='Comparer',exact=True).click()
        expect(page.get_by_role('dialog')).to_be_visible()
        expect(page.locator('.comparison-grid article')).to_have_count(3)
        page.screenshot(path=str(output/'comparison.png'))
        page.get_by_role('button',name='Fermer',exact=True).click()
        page.get_by_role('button',name='Vider la comparaison').click()
        checks.append('three_work_comparison_and_limit')
        page.get_by_role('button',name='Dessins',exact=False).click()
        with page.expect_download() as pending:page.get_by_role('button',name='Exporter CSV').click()
        download=pending.value;download.save_as(output/'selection.csv')
        import csv
        with (output/'selection.csv').open(encoding='utf-8-sig',newline='') as stream:
            exported=list(csv.DictReader(stream))
        assert len(exported)==150 and all(a['category']=='Drawings' for a in exported)
        checks.append('filtered_csv_export')
        page.get_by_role('button',name='Observatoire',exact=True).click()
        expect(page.get_by_role('heading',name='L’observatoire')).to_be_visible()
        expect(page.get_by_text('93%',exact=True)).to_have_count(0)  # culture completeness is global, not sculpture-only
        assert len(page.locator('.bar-row').all())==8
        page.screenshot(path=str(output/'insights.png'))
        checks.append('computed_catalog_insights')
        page.set_viewport_size({'width':390,'height':844})
        page.get_by_role('navigation').get_by_role('button',name='Explorer',exact=True).click()
        expect(page.locator('.art-card')).to_have_count(24)
        assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+1')
        page.locator('.art-card').last.scroll_into_view_if_needed()
        page.wait_for_function('document.querySelector(".art-card:last-child img")?.naturalWidth>0')
        page.evaluate('scrollTo(0,0)')
        page.screenshot(path=str(output/'mobile.png'),full_page=True)
        checks.append('mobile_layout_no_overflow')
        # A new browser session with unavailable API must show a recoverable error.
        fault=context.new_page()
        fault.route('**/api/artworks',lambda route:route.fulfill(status=503,json={'error':'Unavailable'}))
        fault.goto(target+'/collection')
        expect(fault.locator('section[role="alert"]')).to_contain_text('catalogue')
        checks.append('api_error_state')
        assert not errors,errors
        browser.close()
    result={'status':'passed','checks':checks,'count':len(checks),'browser_errors':errors}
    (output/'checks.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
    print(json.dumps(result,indent=2))


if __name__=='__main__':main()
