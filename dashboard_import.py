"""Import an owner-provided eBirdDashboard snapshot without cloud credentials.

Format: compact JSON with taxa [code, scientific, common, category, report_as],
locations [id, name, lat, lon], and checklists
[id, date, time, duration, location_index, [[taxon_index, count], ...]].
Only the owner's own exported checklist data should be used.
"""
import argparse
import csv
import io
import json
from pathlib import Path
from catalog import Catalog

def import_snapshot(cat, raw):
    data=json.loads(raw)
    taxa=data['taxa']; locations=data['locations']; checklists=data['checklists']
    if not checklists or not taxa or not locations:
        raise ValueError('Empty checklist snapshot')
    if len({x[0] for x in checklists})!=len(checklists):
        raise ValueError('Duplicate checklist IDs')
    if len({x[0] for x in taxa})!=len(taxa):
        raise ValueError('Duplicate taxon codes')
    def csv_bytes(header,rows):
        out=io.StringIO(newline='')
        writer=csv.writer(out)
        writer.writerow(header);writer.writerows(rows)
        return out.getvalue().encode('utf-8')
    taxrows=[]
    for code,sci,common,category,report in taxa:
        if not code or not sci or not common or not category:
            raise ValueError('Incomplete taxonomy row')
        taxrows.append((code,sci,common,category,report or ''))
    obs=[]
    for cid,date,clock,duration,loc,entries in checklists:
        if not cid or not entries or not isinstance(loc,int) or not 0<=loc<len(locations):
            raise ValueError('Invalid checklist')
        lid,name,lat,lon=locations[loc]
        for ti,count in entries:
            if not isinstance(ti,int) or not 0<=ti<len(taxa):
                raise ValueError('Invalid taxon reference')
            code,sci,common,category,report=taxa[ti]
            obs.append((cid,common,sci,count,lid,name,lat,lon,date,clock,duration))
    taxcsv=csv_bytes(['SPECIES_CODE','SCIENTIFIC_NAME','COMMON_NAME','CATEGORY','REPORT_AS'],taxrows)
    ebcsv=csv_bytes(['Submission ID','Common Name','Scientific Name','Count','Location ID','Location','Latitude','Longitude','Date','Time','Duration (Min)'],obs)
    # Existing import methods preserve other checklist IDs and existing edits.
    n=cat.import_taxonomy(taxcsv)
    result=cat.import_ebird(ebcsv)
    return dict(result,taxa=n)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data',required=True)
    parser.add_argument('snapshot')
    args=parser.parse_args()
    print(json.dumps(import_snapshot(Catalog(args.data),Path(args.snapshot).read_bytes())))

if __name__=='__main__':
    main()
