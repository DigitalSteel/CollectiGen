from copy import deepcopy
from pathlib import Path

import pytest

from core.training_execution_dataset import package_pairs


def manifest(count=1):
    items, artifacts = [], []
    for index in range(count):
        image, caption = f'images/training/{index}.png', f'images/training/{index}.txt'
        items.append({'role': 'training', 'image_path': image, 'caption_path': caption})
        artifacts.extend([{'path': image, 'transform': {'output_dimensions': [512, 512]}},
                          {'path': caption, 'package_caption': f'generated square {index}'}])
    return {'package_plan': {'items': items}, 'artifacts': artifacts}


def test_ten_thousand_images_are_metadata_only_and_evaluation_is_excluded(tmp_path):
    value = manifest(10000)
    value['package_plan']['items'][0]['role'] = 'holdout'
    result = package_pairs(tmp_path, value)
    assert len(result) == 9999
    assert str(tmp_path / 'images/training/0.png') not in result
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize('name', ['../outside.png', 'C:/outside.png', '/outside.png',
    'images//bad.png', 'images/./bad.png', 'images/../bad.png', 'images\\bad.png'])
def test_package_member_traversal_is_rejected_before_any_file_read(tmp_path, name):
    value = manifest()
    value['package_plan']['items'][0]['image_path'] = name
    with pytest.raises(ValueError, match='path_invalid'):
        package_pairs(tmp_path, value)


@pytest.mark.parametrize('size', [[True, 512], [32, 512], [511, 512], [2048, 2048], [0, 0]])
def test_unbounded_or_lossy_geometry_is_held_before_loading(tmp_path, size):
    value = manifest()
    value['artifacts'][0]['transform']['output_dimensions'] = size
    with pytest.raises(ValueError, match='geometry_unsupported'):
        package_pairs(tmp_path, value)


def test_empty_training_scope_and_duplicate_image_references_are_held(tmp_path):
    value = manifest()
    value['package_plan']['items'].append(deepcopy(value['package_plan']['items'][0]))
    with pytest.raises(ValueError, match='duplicate_path'):
        package_pairs(tmp_path, value)
    value = manifest()
    value['package_plan']['items'][0]['role'] = 'validation'
    with pytest.raises(ValueError, match='empty'):
        package_pairs(tmp_path, value)
