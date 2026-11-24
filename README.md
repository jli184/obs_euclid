# obs_euclid

A set of simple scripts that work with the LSST stack to use
the an lsst.daf.butler.Butler with the Euclid MER data products.


## Prerequisites

### LSST DM Stack
You need an installed copy of the `lsst-scipipe` stack.

If you don't have one, install it. You don't need root permissions.
- Make a sensible new directory (eg. `<wkdir>/lsst_stack`). I don't think it's possible to move this later.
- `cd lsst_stack`
- Download the installer: `curl -OL https://ls.st/lsstinstall`
- Make the installer executable. `chmod 755 lsstinstall`
- Install and specify a version: `./lsstinstall -T v30_0_10`.
  - This will probably take 5/10 mins.
  - You can find what versions are new here: https://rsp.lsst.io/updates/index.html
- `source loadLSST.sh`
- `eups distrib install -t v30_0_10 lsst_distrib`  
  - This step also probably takes 10 mins.

Source & setup your new `lsst-scipipe`

### Euclid Data

The FITS file data are organised as they are downloaded from the IRSA servers
https://irsa.ipac.caltech.edu/ibe/data/euclid/q1/

You can download from AWS:
```
aws s3 sync s3://nasa-irsa-euclid-q1/q1/MER/ ./MER/ \
    --no-sign-request \
    --exclude "*" \
    --include "*/NISP/*" \
    --include "*/VIS/*"

aws s3 cp s3://nasa-irsa-euclid-q1/q1/MER_SEG/ ./MER_SEG/ \
    --recursive \
    --no-sign-request
```

ie.
```
/path/to/data/euclid/data/
  MER/
    [tile-id]/
      NISP/
        EUC_MER_{datasets}_NIR-{H,J,Y}_[tile-id]_[rng]_[isot].fits
      VIS/
        EUC_MER_{datasets}_VIS_[tile-id]_[rng]_[isot].fits
  MER_SEG/
    [tile-id]/
      EUC_MER_FINAL_SEGMAP_[].fits
```

where datasets (ingest keys) are :
  - BGMOD (`bgmod`)
  - BGSUB-MOSAIC (`coadd`)
  - CATALOG-PSF (`catalog-psf-image` & `catalog-psf-table`)
  - GRID-PSF (`grid-psf`)
  - MOSAIC-*-RMS (`rms`)
  - MOSAIC-*-FLAG (`flag`)

and separately:
  - SEGMAP (`segmap`)

## Installing obs_euclid

In your working dir `wkdir`, clone this repo:
`git clone https://github.com/jli184/obs_euclid.git`

You can then install the new `obs_euclid` on top:
- `cd <wkdir>/obs_euclid`
- `python3 -m pip install -e .`
  - Install in editable mode, in case you need to change something.

## Creating the butler

### Setup

To create the butlerized data:

Add two variables to a file `q1-butler-setup`
```
export EUCLID_FILE_DATA_PATH=/path/to/euclid/data
export EUCLID_BUTLER_REPO=/path/to/repo
```
and source it.

The names for the skymap and dataset types and collections are defined in `lsst.obs.euclid.euclid_constants`

### Initializing the butler.

Initialize the new butler with:
  `python3 obs_euclid/scripts/auto_butler.py --init`

It does two main things: creates a `skyMap`, and registers all of the `datasetTypes`

#### Skymap

The skymap is called `euclid_q1`.

Initializing will scrape through all of the VIS coadds and extract the WCS information and build an `lsst.skymap.DiscreteSkyMap`, where each tract is defined as a single Euclid tile, as one very large patch.

There are 24 of 352 tiles that are not the "normal" 19200x19200 pixels.
The largest are (21600, 19200) and (19200, 21600) - so max 21600 in both x/y. So actually we set the patch size in pixels to (21600, 21600).
The Butler is flexible enough that when it loads the data from FITS file,
it will read the all of the data.


## Dataset Types

The dataset types are defined/registered after skymap.
They are defined & registered in a module `lsst.obs.euclid.define_datasets`. 

### Image files

There are a few datasets/collections which are the `ExposureF` (float32) storage class.

- `euclidCoadd`
- `euclidBgMod`
- `euclidGridPsf`
- `euclidRmsMap`

There are also
- `euclidFlagMap`
are storage class `ExposureI` (int32).

They are all ingested as `symlink`, so no actual data is written for each of these files. They are loaded in about 2 mins each.

### PSF files

The catalog-psf files are ingested into two datasets, `euclidCatalogPsfImage` and `euclidCatalogPsfTable`.
`euclidCatalogPsfImage` can be ingested with `symlink`, and `euclidCatalogPsfTable` is ingested with PUT as AstropyTables.

*Note: the psf files are 1-indexed, so the psf images and tables are in hdu[1] and hdu[2]. Same goes for the table data within the files, if read in incorrectly, every star is off by around 0.14".*

### Segmentation Maps

The segmentation maps (`euclidSegMap`) are int64 FITS, so there is no native Butler storage class that can hold them.

We read these in and write them to the `NumpyArray` storage class.
However this means that they need to be physically written to disk.
This took around 30mins using the hardware at DK-IDAC. It also means that there is unfortunately no WCS information stored with them. 

But as the WCS for all image products is the same for a single tile, when you find the bounding box for a product with WCS available (eg. coadds), the same bbox should apply to the segmap.


## Loading the data

Load the datasets with eg.:
-  `python3 obs_euclid/scripts/auto_butler.py --dataset coadd`
-  `python3 obs_euclid/scripts/auto_butler.py --dataset rms`
-  `python3 obs_euclid/scripts/auto_butler.py --dataset bgmod`
-  `python3 obs_euclid/scripts/auto_butler.py --dataset flag`
-  `python3 obs_euclid/scripts/auto_butler.py --dataset segmap`
-  `python3 obs_euclid/scripts/auto_butler.py --dataset grid-psf`
-  `python3 obs_euclid/scripts/auto_butler.py --dataset catalog-psf-table`
-  `python3 obs_euclid/scripts/auto_butler.py --dataset catalog-psf-image`

The Chained collection is called `Euclid/Q1`.

## Querying the butler

You can make basic queries with Butler.query_datasets().
```
>>> from lsst.daf.butler import Butler
>>> b = Butler("/path/to/repo")
>>> coadd_refs = b.query_datasets(
...    "euclidCoadd", where="band.name='J'", limit=10, collections="Euclid/Q1"
... )
>>> print(coadd_refs[0])
>>> print(b.getURI(coadd_refs[0]).ospath)
>>> im_data = b.get(coadd_refs[0])
>>> print(im_data.wcs) # wcs to make transforms
>>> print(im_data.image.array) # pixel data
```
and similar for dataset types `euclidBgMod`, `euclidRmsMap`, `euclidFlagMap`, `euclidGridPsf`, `euclidSegMap`

Because the skymap is made of tracts, you can do spatial queries:
```
>>> ra = 60.3132
>>> dec = -51.0
>>> spatial_q = f"band.name='J' AND tract.region OVERLAPS POINT({ra}, {dec})"
>>> spatial_refs = b.query_datasets(
...     "euclidCoadd", where=spatial_q, collections="Euclid/Q1"
... )
>>> print(len(spatial_refs)) # Should be one, at the centre of a tile
>>> im = b.get(spatial_refs[0])
```

## Issues

- Ingesting images segmaps without physically writing to disk - would give faster ingest.
