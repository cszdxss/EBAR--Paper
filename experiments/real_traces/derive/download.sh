#!/bin/bash
# Downloads the public data sets that derive.py reads into DATA (anonymous HTTPS; about 1.4 GB).
#   bash download.sh DATA [vienna] [donext] [ucc5g] [sigcomm22] [openireland]     (default: all five)
# Needs curl, git and unzip.  Sources and licences: ../README.md.
set -eu
DATA=$1; shift
mkdir -p "$DATA"; cd "$DATA"
SETS=${*:-vienna donext ucc5g sigcomm22 openireland}
for s in $SETS; do
  case $s in
    vienna)       # Vienna 4G/5G Drive-Test Dataset, Zenodo record 21372657 (version 1.0.5), CC BY 4.0
      mkdir -p vienna_4g5g && cd vienna_4g5g
      curl -L -o Vienna-full-4G-5G-dataset-v1.0.5.zip "https://zenodo.org/records/21372657/files/Vienna-full-4G-5G-dataset-v1.0.5.zip?download=1"
      unzip -o Vienna-full-4G-5G-dataset-v1.0.5.zip 'Vienna-full-4G-5G-dataset-main/LICENSE' 'Vienna-full-4G-5G-dataset-main/README.md' \
        'Vienna-full-4G-5G-dataset-main/phone/phone_data_lte.csv' 'Vienna-full-4G-5G-dataset-main/estimated_cell_info/cell_info_final_lte.csv'
      cd ..;;
    donext)       # DoNext, TUDOdata doi:10.17877/TUDODATA-2026-T6MYPO, CC BY 4.0 (data files 81638 and 81633)
      mkdir -p donext/mobile donext/hbahn
      curl -L -o donext/mobile/cell_data.csv "https://data.tu-dortmund.de/api/access/datafile/81638"
      curl -L -o donext/hbahn/cell_data.csv "https://data.tu-dortmund.de/api/access/datafile/81633";;
    ucc5g)        # Beyond Throughput, The Next Generation (UCC 5G), github.com/uccmisl/5Gdataset, GPL-3.0
      git clone --depth 1 https://github.com/uccmisl/5Gdataset uccmisl_5g
      (cd uccmisl_5g && unzip -o 5G-production-dataset.zip -x '__MACOSX/*' '*.DS_Store');;
    sigcomm22)    # Vivisecting Mobility Management in 5G Cellular Networks, github.com/SIGCOMM22-5GMobility/artifact
      GIT_LFS_SKIP_SMUDGE=1 git clone --depth 1 https://github.com/SIGCOMM22-5GMobility/artifact sigcomm22_5gmobility;;
    openireland)  # Mobility Dataset from a 7.2 O-RAN deployment, Mendeley Data doi:10.17632/khxgr6m8wz.1, CC BY 4.0
      mkdir -p openireland_oran
      base=https://data.mendeley.com/public-files/datasets/khxgr6m8wz/files
      for f in 1:f3b4ac26-4a1b-463d-8278-fc775d554873 2:58b5033c-3dd0-498e-b630-e0b04d24a66d 3:79442865-9fa7-4acb-8ff1-eb5561762137 \
               4:b500a78b-2262-449c-9f2e-22fada369db9 5:1d5c78fb-5881-4c58-bc00-3da7ec791903 6:cb3e0b42-d2c2-4639-b815-43f8a8cbaaf5; do
        curl -L -o "openireland_oran/handover_events_${f%%:*}.txt" "$base/${f#*:}/file_downloaded"
      done;;
    *) echo "unknown data set $s"; exit 2;;
  esac
done
