import os
import random

import cv2
import numpy as np
import requests
from tqdm.auto import tqdm


IMAGENET_URL_API = 'https://www.image-net.org/api/text/imagenet.synset.geturls?wnid={wnid}'


class ImageNet:
    """Fetch Images and Labels from ImageNet:

    Parameters
    ----------
    img_shape: tuple (rows, cols, colors)
    total_img: int, default=None
    img_per_cat: int, default=None
        give either total_img or img_per_cat
    verbose: int (0, 1, -1), default=0
    timeout: float, default=10
        seconds to wait for each download

    Attributes
    ----------
    images_ : numpy.array of images (RGB, or one channel when colors == 1)
    labels_ : list of labels

    Notes
    -----
    ImageNet has retired its public URL-list API, so ``fetch`` may find no
    images for a synset. The arrays returned only contain images that were
    actually downloaded.

    Examples
    --------
    >>> from swachhdata.image import ImageNet
    >>> indt = {'Automobile': 'n02814533'}
    >>> imgnet = ImageNet(img_shape=(32, 32, 3), total_img=100, verbose=1)
    >>> images, labels = imgnet.fetch(indt)
    """

    def __init__(self, img_shape, total_img=None, img_per_cat=None, verbose=0, timeout=10):
        if total_img is None and img_per_cat is None:
            raise ValueError('ImageNet: give either total_img or img_per_cat')
        if len(img_shape) != 3:
            raise ValueError(f'ImageNet: img_shape must be (rows, cols, colors), got {img_shape!r}')
        self._nos = total_img
        self._nos_cat = img_per_cat
        self._shape = tuple(img_shape)
        self._verbose = verbose
        self._verbose_status = verbose != -1
        self._timeout = timeout
        self.images_ = None
        self.labels_ = []

    def _url_to_image(self, url):
        resp = requests.get(url, timeout=self._timeout)
        resp.raise_for_status()
        image = np.frombuffer(resp.content, dtype='uint8')
        image = cv2.imdecode(image, cv2.IMREAD_COLOR)
        if image is None:
            raise ValueError(f'Could not decode an image from {url}')
        return image

    def _get_imagelist(self, wnid):
        resp = requests.get(IMAGENET_URL_API.format(wnid=wnid), timeout=self._timeout)
        resp.raise_for_status()
        return [url.strip() for url in resp.text.splitlines() if url.strip()]

    def _per_category(self, n_categories):
        if self._nos is not None:
            return self._nos // n_categories
        return self._nos_cat

    def _format(self, img):
        rows, cols, colors = self._shape
        img = cv2.resize(img, (cols, rows))  # cv2 takes (width, height)
        if colors == 1:
            return cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)[..., np.newaxis]
        return cv2.cvtColor(img, cv2.COLOR_BGR2RGB)

    def fetch(self, INdict):
        """Fetches Images from ImageNet
        Parameters
        ----------
        INdict : python dictionary {label: wnid}

        Returns
        -------
        images : numpy.array of images
        labels : list of labels
        """
        if not INdict:
            raise ValueError('ImageNet.fetch: INdict is empty')

        per_cat = self._per_category(len(INdict))
        images = np.zeros((per_cat * len(INdict),) + self._shape)
        labels = []
        idx = 0

        for synset, wnid in INdict.items():
            try:
                urls = self._get_imagelist(wnid)
            except (requests.RequestException, ValueError):
                urls = []

            progress = tqdm(total=per_cat, position=0, leave=self._verbose_status,
                            disable=self._verbose not in (-1, 1))
            progress.set_postfix({f'{synset}': wnid})

            fetched = 0
            for url in urls:  # stops when the URLs run out
                if fetched >= per_cat:
                    break
                try:
                    images[idx] = self._format(self._url_to_image(url))
                except (requests.RequestException, ValueError, cv2.error):
                    continue
                labels.append(synset)
                idx += 1
                fetched += 1
                progress.update(1)
            progress.close()

        self.images_ = images[:idx]
        self.labels_ = labels
        return self.images_, self.labels_


class ImageReader:
    """Read every image in a directory into one numpy array.

    Parameters
    ----------
    image_size: tuple (rows, cols), default=(256, 256)
    color_mode: str ('rgb', 'grayscale'), default='rgb'
    interpolation: cv2 interpolation flag, default=cv2.INTER_AREA

    Examples
    --------
    >>> reader = ImageReader(image_size=(64, 64))
    >>> images, labels = reader.read('data/train', 'train', labeled=True)
    >>> reader.train.shape, len(reader.train_labels_)
    """

    def __init__(self, image_size=(256, 256), color_mode='rgb', interpolation=cv2.INTER_AREA):
        if color_mode not in ('rgb', 'grayscale'):
            raise ValueError(f"color_mode must be 'rgb' or 'grayscale', got {color_mode!r}")
        self._image_size = tuple(image_size)
        self._grayscale = color_mode == 'grayscale'
        self._color_shape = 1 if self._grayscale else 3
        self._interpolation = interpolation

    def _load(self, path):
        """Return the formatted image at ``path``, or None if it is not an image."""
        flag = cv2.IMREAD_GRAYSCALE if self._grayscale else cv2.IMREAD_COLOR
        img = cv2.imread(path, flag)
        if img is None:
            return None
        rows, cols = self._image_size
        img = cv2.resize(img, (cols, rows), interpolation=self._interpolation)
        if self._grayscale:
            return img[..., np.newaxis].astype('float32')
        return cv2.cvtColor(img, cv2.COLOR_BGR2RGB).astype('float32')

    @staticmethod
    def _files(directory):
        return sorted(
            os.path.join(directory, name) for name in os.listdir(directory)
            if os.path.isfile(os.path.join(directory, name)) and not name.startswith('.')
        )

    def _stack(self, images):
        if not images:
            return np.zeros((0,) + self._image_size + (self._color_shape,), dtype='float32')
        return np.stack(images)

    def _labeled_directory(self, directory):
        images, labels = [], []
        for label in sorted(os.listdir(directory)):
            label_dir = os.path.join(directory, label)
            if not os.path.isdir(label_dir) or label.startswith('.'):
                continue
            for path in self._files(label_dir):
                img = self._load(path)
                if img is not None:
                    images.append(img)
                    labels.append(label)
        return self._stack(images), labels

    def _unlabeled_directory(self, directory):
        images = [img for img in map(self._load, self._files(directory)) if img is not None]
        return self._stack(images)

    def read(self, directory, name, labeled=False):
        """Read ``directory``.

        With ``labeled=True`` every sub-directory is a label. The images are
        stored as ``self.<name>`` and the labels as ``self.<name>_labels_``.

        Returns
        -------
        images (and labels when labeled=True)
        """
        if not os.path.isdir(directory):
            raise NotADirectoryError(directory)

        if labeled:
            images, labels = self._labeled_directory(directory)
            setattr(self, name, images)
            setattr(self, f'{name}_labels_', labels)
            return images, labels

        images = self._unlabeled_directory(directory)
        setattr(self, name, images)
        return images


def image_split(images, labels, split_size=0.5, random_state=None):
    """Split Images and Labels
    Returns in format (train, test, train_label, test_label)
    Where train > test

    The split is stratified: every label is split in the same proportion.
    ``split_size`` is the fraction of each label that goes to the smaller
    part when it is below 0.5, or to the larger part when it is 0.5 or more.

    Parameters
    ----------
    images: numpy.array
    labels: list
    split_size: float (0 < split_size < 1), default=0.5
    random_state: int, default=None

    Examples
    --------
    >>> from swachhdata.image import image_split
    >>> train, test, train_label, test_label = image_split(images, labels, split_size=0.3, random_state=123)
    """
    if not 0 < split_size < 1:
        raise ValueError(f'split_size must be between 0 and 1, got {split_size!r}')
    images = np.asarray(images)
    if len(images) != len(labels):
        raise ValueError(f'Got {len(images)} images but {len(labels)} labels')

    # A private generator: do not reset the global random state.
    rng = random.Random(random_state)
    ind1, ind2 = [], []

    for cat in sorted(set(labels), key=str):
        ind = [i for i, x in enumerate(labels) if x == cat]
        rng.shuffle(ind)
        cut = round(len(ind) * split_size)
        if split_size >= 0.5:
            ind1.extend(ind[:cut])
            ind2.extend(ind[cut:])
        else:
            ind2.extend(ind[:cut])
            ind1.extend(ind[cut:])

    label1 = np.take(labels, ind1)
    label2 = np.take(labels, ind2)
    return images[ind1], images[ind2], label1, label2
