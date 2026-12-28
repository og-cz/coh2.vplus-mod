exec(open('/work/asset/headview.py').read())
O='/work/out/uniform/'; SA=cv2.imread('sa_v1.png'); h='base_head_05'
P=lambda im,n:cv2.putText(im.copy(),n,(16,36),cv2.FONT_HERSHEY_SIMPLEX,.8,(255,255,255),2,cv2.LINE_AA)
cv2.imwrite(O+'SA uniform layout.png',np.hstack([P(withhead(SA,h,0,1000,580,0,2.0),'FRONT'),P(withhead(SA,h,80,1000,440,0,2.0),'LEFT SIDE'),P(withhead(SA,h,180,1000,580,0,2.0),'BACK'),P(withhead(SA,h,15,1000,800,1.38,1.98),'CLOSE-UP')]))
