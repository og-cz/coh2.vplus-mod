exec(open('/work/asset/tie2.py').read())
cv2.imwrite('ss_black_v4.png',out); np.save('/tmp/NM.npy',NM)
cv2.imwrite('/tmp/t.png',np.hstack([cv2.resize(np.clip(can,0,255).astype(np.uint8),(800,775)),view(out,0,775,800,1.455,1.765),view(out,40,775,800,1.455,1.765)]))
