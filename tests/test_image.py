import os
import random

import numpy as np
import pytest

cv2 = pytest.importorskip('cv2')
requests = pytest.importorskip('requests')

from swachhdata.image import ImageNet, ImageReader, image_split  # noqa: E402


def write_image(path, color=(0, 0, 255), size=(20, 30)):
    """Write a solid BGR image of size (rows, cols)."""
    img = np.zeros(size + (3,), dtype='uint8')
    img[:] = color
    assert cv2.imwrite(str(path), img)


@pytest.fixture
def labeled_dir(tmp_path):
    for label, color, count in [('cats', (0, 0, 255), 2), ('dogs', (255, 0, 0), 3)]:
        folder = tmp_path / label
        folder.mkdir()
        for i in range(count):
            write_image(folder / f'{i}.png', color)
    (tmp_path / 'dogs' / 'notes.txt').write_text('not an image')
    (tmp_path / '.DS_Store').write_text('junk')
    (tmp_path / 'stray.png').write_bytes(b'')
    return tmp_path


class TestImageReader:
    def test_labeled(self, labeled_dir):
        reader = ImageReader(image_size=(8, 12))
        images, labels = reader.read(str(labeled_dir), 'train', labeled=True)
        # Regression: every image used to come back as zeros, all in slot 0.
        assert images.shape == (5, 8, 12, 3)
        assert labels == ['cats', 'cats', 'dogs', 'dogs', 'dogs']
        assert reader.train is images and reader.train_labels_ is labels
        # Converted to RGB: cats were pure red, dogs pure blue.
        assert tuple(images[0, 0, 0]) == (255.0, 0.0, 0.0)
        assert tuple(images[-1, 0, 0]) == (0.0, 0.0, 255.0)

    def test_unlabeled(self, labeled_dir):
        images = ImageReader(image_size=(8, 8)).read(str(labeled_dir / 'dogs'), 'test')
        assert images.shape == (3, 8, 8, 3)

    def test_grayscale(self, labeled_dir):
        images, _ = ImageReader(image_size=(4, 6), color_mode='grayscale').read(
            str(labeled_dir), 'gray', labeled=True)
        assert images.shape == (5, 4, 6, 1)

    def test_empty_directory(self, tmp_path):
        images = ImageReader(image_size=(4, 4)).read(str(tmp_path), 'empty')
        assert images.shape == (0, 4, 4, 3)

    def test_missing_directory(self, tmp_path):
        with pytest.raises(NotADirectoryError):
            ImageReader().read(str(tmp_path / 'missing'), 'x')

    def test_invalid_color_mode(self):
        with pytest.raises(ValueError):
            ImageReader(color_mode='cmyk')


class TestImageSplit:
    def setup_method(self):
        self.labels = ['a'] * 10 + ['b'] * 20
        self.images = np.arange(30).reshape(30, 1, 1, 1).astype(float)

    def test_sizes_and_stratification(self):
        train, test, train_l, test_l = image_split(self.images, self.labels, split_size=0.3, random_state=1)
        assert len(train) == 21 and len(test) == 9
        assert list(test_l).count('a') == 3 and list(test_l).count('b') == 6

    def test_large_split_size(self):
        train, test, _, _ = image_split(self.images, self.labels, split_size=0.8, random_state=1)
        assert len(train) == 24 and len(test) == 6

    def test_images_match_labels(self):
        train, test, train_l, test_l = image_split(self.images, self.labels, split_size=0.3, random_state=2)
        for imgs, labs in ((train, train_l), (test, test_l)):
            for img, lab in zip(imgs, labs):
                assert self.labels[int(img.ravel()[0])] == lab

    def test_no_image_lost_or_duplicated(self):
        train, test, _, _ = image_split(self.images, self.labels, split_size=0.4, random_state=3)
        seen = sorted(np.concatenate([train, test]).ravel().tolist())
        assert seen == list(range(30))

    def test_reproducible(self):
        a = image_split(self.images, self.labels, split_size=0.3, random_state=7)
        b = image_split(self.images, self.labels, split_size=0.3, random_state=7)
        assert np.array_equal(a[0], b[0])

    def test_does_not_touch_global_random_state(self):
        random.seed(0)
        expected = random.random()
        random.seed(0)
        image_split(self.images, self.labels, random_state=5)
        assert random.random() == expected

    @pytest.mark.parametrize('size', [0, 1, -0.1, 1.5])
    def test_invalid_split_size(self, size):
        with pytest.raises(ValueError):
            image_split(self.images, self.labels, split_size=size)

    def test_length_mismatch(self):
        with pytest.raises(ValueError):
            image_split(self.images, self.labels[:-1])


class FakeImageNet(ImageNet):
    """ImageNet with the network replaced by local data."""

    def __init__(self, url_lists, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.url_lists = url_lists

    def _get_imagelist(self, wnid):
        if wnid not in self.url_lists:
            raise requests.RequestException('down')
        return self.url_lists[wnid]

    def _url_to_image(self, url):
        if url.startswith('bad'):
            raise requests.RequestException('404')
        img = np.zeros((10, 10, 3), dtype='uint8')
        img[:] = (0, 0, 255)
        return img


class TestImageNet:
    def test_requires_a_count(self):
        # Regression: used to crash later with a TypeError.
        with pytest.raises(ValueError):
            ImageNet(img_shape=(8, 8, 3))

    def test_total_img(self):
        net = FakeImageNet({'n1': ['u1', 'u2', 'u3'], 'n2': ['v1', 'v2', 'v3']}, img_shape=(4, 6, 3), total_img=4)
        images, labels = net.fetch({'cat': 'n1', 'dog': 'n2'})
        assert images.shape == (4, 4, 6, 3)
        assert labels == ['cat', 'cat', 'dog', 'dog']
        assert tuple(images[0, 0, 0]) == (255.0, 0.0, 0.0)  # RGB

    def test_img_per_cat(self):
        # Regression: img_per_cat alone used to crash (comparison instead of assignment).
        net = FakeImageNet({'n1': ['u1', 'u2']}, img_shape=(4, 4, 3), img_per_cat=2)
        images, labels = net.fetch({'cat': 'n1'})
        assert images.shape == (2, 4, 4, 3) and labels == ['cat', 'cat']

    def test_skips_failures_and_stops_when_urls_run_out(self):
        # Regression: running out of URLs used to loop forever.
        net = FakeImageNet({'n1': ['bad1', 'u1', 'bad2']}, img_shape=(4, 4, 3), img_per_cat=5)
        images, labels = net.fetch({'cat': 'n1'})
        assert images.shape == (1, 4, 4, 3) and labels == ['cat']

    def test_unreachable_synset(self):
        net = FakeImageNet({}, img_shape=(4, 4, 3), img_per_cat=2)
        images, labels = net.fetch({'cat': 'n1'})
        assert images.shape == (0, 4, 4, 3) and labels == []

    def test_grayscale(self):
        net = FakeImageNet({'n1': ['u1']}, img_shape=(4, 4, 1), img_per_cat=1)
        images, _ = net.fetch({'cat': 'n1'})
        assert images.shape == (1, 4, 4, 1)

    def test_labels_reset_between_fetches(self):
        net = FakeImageNet({'n1': ['u1']}, img_shape=(4, 4, 3), img_per_cat=1)
        net.fetch({'cat': 'n1'})
        _, labels = net.fetch({'cat': 'n1'})
        assert labels == ['cat']

    def test_empty_dict(self):
        with pytest.raises(ValueError):
            ImageNet(img_shape=(4, 4, 3), img_per_cat=1).fetch({})

    def test_url_to_image_decodes_and_times_out(self, monkeypatch):
        ok, encoded = cv2.imencode('.png', np.zeros((3, 5, 3), dtype='uint8'))
        calls = {}

        class Response:
            content = encoded.tobytes()

            def raise_for_status(self):
                pass

        def fake_get(url, timeout):
            calls['timeout'] = timeout
            return Response()

        monkeypatch.setattr(requests, 'get', fake_get)
        img = ImageNet(img_shape=(4, 4, 3), img_per_cat=1, timeout=3)._url_to_image('http://x')
        assert img.shape == (3, 5, 3)
        assert calls['timeout'] == 3

    def test_get_imagelist_parses_lines(self, monkeypatch):
        class Response:
            text = 'http://a.jpg\r\nhttp://b.jpg\r\n\r\n'

            def raise_for_status(self):
                pass

        monkeypatch.setattr(requests, 'get', lambda url, timeout: Response())
        urls = ImageNet(img_shape=(4, 4, 3), img_per_cat=1)._get_imagelist('n1')
        assert urls == ['http://a.jpg', 'http://b.jpg']
