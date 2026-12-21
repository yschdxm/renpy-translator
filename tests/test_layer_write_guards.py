import pytest

from database import ProjectDatabase
from services.tl_layer_isolation import (
    apply_layer_archive, apply_layer_restore, preview_layer_archive, preview_layer_restore,
)


@pytest.fixture()
def layers(tmp_path):
    db = ProjectDatabase(str(tmp_path / 'layers.db'))
    try:
        db.set_meta('tl_target_language', 'chinese')
        base = dict(tl_identifier='a_1', tl_file='a.rpy', original_text='Hello')
        db.insert_dialogues([dict(base, tl_language=lang) for lang in ('chinese', 'Chinese')])
        db.save_tl_units([
            dict(base, tl_language=lang, unit_key=lang, row_kind='dialogue',
                 is_active_layer=lang == 'chinese', translated_text='Hi', is_translated=True)
            for lang in ('chinese', 'Chinese')
        ])
        db._conn.execute("UPDATE tl_units SET row_id=2 WHERE unit_key='Chinese'")
        db._conn.commit()
        yield db
    finally:
        db.close()


def test_archive_requires_configured_target_and_active_business_rows(layers):
    wrong = preview_layer_archive(layers, 'Chinese')
    assert not wrong['can_apply']
    with pytest.raises(ValueError, match='活动层'):
        apply_layer_archive(layers, wrong['digest'], 'Chinese')
    layers._conn.execute('DELETE FROM dialogues WHERE id=1')
    layers._conn.commit()
    plan = preview_layer_archive(layers)
    assert not plan['can_apply']
    with pytest.raises(ValueError, match='全量归档'):
        apply_layer_archive(layers, plan['digest'])
    assert layers.get_dialogue(2)


@pytest.mark.parametrize('change', [
    'DELETE FROM tl_layer_archive',
    "UPDATE tl_units SET row_id=1 WHERE unit_key='Chinese'",
    "DELETE FROM tl_units WHERE unit_key='Chinese'",
])
def test_restore_checks_archived_content_and_refs(layers, change):
    batch = apply_layer_archive(layers, preview_layer_archive(layers)['digest'])['batch_id']
    plan = preview_layer_restore(layers, batch)
    assert plan['can_apply']
    layers._conn.execute(change)
    layers._conn.commit()
    with pytest.raises(ValueError):
        apply_layer_restore(layers, batch, plan['digest'])
    assert layers._conn.execute('SELECT status FROM tl_layer_archive_batches').fetchone()[0] == 'archived'


def test_migration_rejects_wrong_target_file_and_manual_ignore(layers):
    assert not layers.preview_layer_migration('chinese', 'Chinese')['digest']
    plan = layers.preview_layer_migration('Chinese')
    assert plan['migratable_translated'] == 1
    layers._conn.execute("UPDATE dialogues SET tl_file='b.rpy' WHERE id=1")
    layers._conn.commit()
    assert not layers.preview_layer_migration('Chinese')['migratable_translated']
    with pytest.raises(ValueError):
        layers.apply_layer_migration('Chinese', plan['digest'])
    layers._conn.execute("UPDATE dialogues SET tl_file='a.rpy', ignored_binding='keep' WHERE id=1")
    layers._conn.commit()
    assert layers.preview_layer_migration('Chinese')['skipped_manual_protected'] == 1
