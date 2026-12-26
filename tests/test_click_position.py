import asyncio
import socket
from pathlib import Path
from urllib.parse import quote

import pytest

from src.agent.browser import Browser, BrowserConfig
from src.agent.tools.service import click_tool, type_tool

try:
    CHROME = Browser(BrowserConfig(browser='chrome'))._get_executable()
except FileNotFoundError:
    CHROME = ''

pytestmark = pytest.mark.skipif(not Path(CHROME).is_file(), reason='needs Chrome')

BOX = 'position:absolute;left:100px;width:200px;height:40px'
PAGE = f'''<!DOCTYPE html><body style="margin:0"><div style="height:3000px;position:relative">
<button style="{BOX};top:300px" onclick="this.textContent='hit'">target</button>
<input aria-label="field" style="{BOX};top:400px"></div>'''


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(('127.0.0.1', 0))
        return s.getsockname()[1]


@pytest.mark.parametrize('scroll_y', [0, 200])
def test_click_and_type_reach_the_element_after_scrolling(tmp_path, scroll_y):
    (tmp_path / 'Default').mkdir()  # otherwise the user's real cookies are copied in

    async def run():
        browser = Browser(BrowserConfig(
            browser='chrome', headless=True, cdp_port=_free_port(), user_data_dir=str(tmp_path),
        ))

        async def index_of(name):
            state = await browser.get_state(use_vision=False)
            return [n.name for n in state.dom_state.interactive_nodes].index(name)

        try:
            await browser.ensure_open()
            await click_then_type(browser, index_of)
            return await browser.execute_script(
                "[document.querySelector('button').textContent, document.querySelector('input').value]"
            )
        finally:
            await browser.close()

    async def click_then_type(browser, index_of):
        await browser.send('Page.navigate', {'url': 'data:text/html,' + quote(PAGE)},
                           session_id=browser._get_current_session_id())
        await asyncio.sleep(1)
        await browser.execute_script(f'window.scrollTo(0, {scroll_y})')
        await click_tool.function(index=await index_of('target'), session=browser)
        await browser.execute_script(f'window.scrollTo(0, {scroll_y})')
        await type_tool.function(index=await index_of('field'), text='new', session=browser)

    assert asyncio.run(run()) == ['hit', 'new']
