"""Keep saved controls across views expanded to already-known emitters only."""
CONTROL_KEYS=('id','position','powerW','azimuth','tilt','beam','blend','color','virtual','height','heightBasis','positionBasis')

def controls_compatible(previous_regions,current_regions):
    if not previous_regions or set(previous_regions)!=set(current_regions):return False
    def collect(regions):
        global_layout={};regional_ids={}
        for name,data in regions.items():
            ids=set()
            for light in data['lights']:
                row={key:light.get(key) for key in CONTROL_KEYS};identity=row['id']
                if identity in ids:return None,None
                if identity in global_layout and global_layout[identity]!=row:return None,None
                ids.add(identity);global_layout[identity]=row
            regional_ids[name]=ids
        return global_layout,regional_ids
    old,old_ids=collect(previous_regions);new,new_ids=collect(current_regions)
    if old is None or new is None or old!=new:return False
    # An old selected light must still be selectable in its saved region.
    return all(ids<=new_ids[name] for name,ids in old_ids.items())
