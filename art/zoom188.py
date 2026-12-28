import sys; sys.argv=['x']; sys.path[:0]=['/work','/work/asset']
import mkasset as m
G='e41b7f0a5d2c4c96a3f8160b9d7e25c4'; m.GUID=G
sc=lambda w:('import("ScarUtil.scar")\r\nimport("Fatalities/Fatalities.scar")\r\nimport("winconditions/%s.scar")\r\n\r\nlocal function VPlus_Zoom()\r\n\tCamera_SetTuningValue(TV_DistMax, 100)\r\nend\r\n\r\nScar_AddInit(VPlus_Zoom)\r\n'%w).encode()
def win(n,f,vp): return ('name = "%s"\r\nscar_file = "data:scar/winconditions/%s.scar"\r\nfe_name = "%s"\r\nfe_priority = 0\r\nscore_display = %s\r\nshow_time = true\r\nrequires_vp_ticker = %s\r\n'%(n,f,n,'vp_ticker' if vp else 'time','true' if vp else 'false')+('' if vp else 'entity_replacements = \r\n{\r\n\t{\r\n\t\toriginal = "ebps/gameplay/victory_point",\r\n\t\treplacement = "ebps/gameplay/territory_point_mp",\r\n\t},\r\n}\r\n')).encode()
F={'game/winconditions/vplus_zoom_vp.win':win('V+ Zoom: Victory Points','vplus_zoom_vp',True),'game/winconditions/vplus_zoom_an.win':win('V+ Zoom: Annihilation','vplus_zoom_an',False),'scar/winconditions/vplus_zoom_vp.scar':sc('victorypointplusannihilate'),'scar/winconditions/vplus_zoom_an.scar':sc('annihilate')}
I={G+'.info':('hidden = false\r\nname = "V+ Zoom"\r\ndescription = "Zoom out about 2.6 times as far. Nothing else changes. Set Image Quality to Higher or above, or units can disappear far away."\r\ndependencies = \r\n{\r\n}\r\n').encode()}
m.sga('/tmp/zm/VPlus_Zoom.sga',F,I)
