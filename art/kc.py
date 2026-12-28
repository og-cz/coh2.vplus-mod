exec(open('/work/asset/kit.py').read())
for src,o in (('ss_black_officer','a'),('v_ss_officer_c','c')):
    f=Front(cv2.imread('/work/asset/final_%s.png'%src),G['lod0_body'],-.2,.2,1.5,1.8,4800); medal(f,.0,1.634,.054,.62); cv2.imwrite('/work/asset/final_v_kc_%s.png'%o,f.back())
