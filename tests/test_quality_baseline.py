from rt_home import home
import pytest


def test_sample_is_repeatable(tmp_path, sample_project, model_script):
    assert home() == tmp_path
    assert len(sample_project.get_dialogues_filtered('all', 'a', '')) == 100
    assert sample_project.get_ui_text(1)['original_text'] == '{b}Start{/b}'
    queue, send = model_script
    queue.extend([TimeoutError(), {'usage': {}}, lambda **params: params])
    with pytest.raises(TimeoutError):
        send()
    assert send()['usage'] == {}
    assert send(model='mock') == {'model': 'mock'}
    with pytest.raises(AssertionError):
        send()
