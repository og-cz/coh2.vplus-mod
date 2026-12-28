set -e; cd /work/coh2.vplus-mod; export VPLUS_VANILLA_ATTR=$PWD/vanilla/attribdata/attrib VPLUS_UNIFORMS=1
cp -r output /tmp/output_keep
python3 tools/build_vplus.py > /tmp/bldt.log; grep -vE "^  " /tmp/bldt.log | tail -25; python3 tools/schema_check.py | tail -1; python3 tools/verify.py | grep -E "FAIL|failure|ALL" | cut -c1-900 || true
VPLUS_GUID=5b1e48c07d3a4f62a9c81480d2f7e614 VPLUS_NAME="COH2 V+ Mod TEST - FIXED" VPLUS_OUT=/tmp/VPlus_Test.sga python3 tools/pack.py | tail -1
S=$(ls -d /work/sga-tools|head -1); rm -rf /tmp/y_t; mkdir /tmp/y_t; python3 $S/sga_extract.py /tmp/VPlus_Test.sga /tmp/y_t > /dev/null; python3 $S/check_ids.py /tmp/y_t/attrib/attrib | tail -2; python3 /work/refchk.py /tmp/y_t 5b1e48c07d3a4f62a9c81480d2f7e614 | tail -2
