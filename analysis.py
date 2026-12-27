"""Reproduce Zippto Night Owl analysis. Run: python analysis.py --zip data/zippto_night_owl_v1.1.zip"""
import argparse, zipfile, json
from pathlib import Path
import pandas as pd, numpy as np
from scipy import stats

def run(zip_path, out_dir):
    out=Path(out_dir); out.mkdir(parents=True,exist_ok=True)
    z=zipfile.ZipFile(zip_path)
    orders=pd.read_csv(z.open("orders.csv")); customers=pd.read_csv(z.open("customers.csv"))
    stores=pd.read_csv(z.open("stores.csv")); costs=pd.read_csv(z.open("cost_rider_by_hour.csv"))
    sheet=json.loads(z.read("cost_sheet.json"))
    citymap={"Bengaluru":"Bengaluru","bengaluru":"Bengaluru","Bangalore":"Bengaluru","BLR":"Bengaluru",
      "Mumbai":"Mumbai","mumbai":"Mumbai","Bombay":"Mumbai","Gurugram":"Gurugram","gurugram":"Gurugram",
      "Gurgaon":"Gurugram","Hyderabad":"Hyderabad","hyderabad":"Hyderabad","Hyd":"Hyderabad"}
    utc=orders.created_at.astype(str).str.endswith("Z")
    dt=pd.Series(pd.NaT,index=orders.index,dtype="datetime64[ns]")
    dt.loc[utc]=(pd.to_datetime(orders.loc[utc,"created_at"],utc=True).dt.tz_convert("Asia/Kolkata").dt.tz_localize(None).values)
    dt.loc[~utc]=pd.to_datetime(orders.loc[~utc,"created_at"]).values
    orders["created_ist"]=dt; orders["city_clean"]=orders.city.astype(str).str.strip().map(citymap)
    orders["is_utc_raw"]=utc
    orders=orders.sort_values(["order_id","is_utc_raw"]).drop_duplicates("order_id",keep="first")
    refunds=orders[(orders.status=="REFUNDED")&(~orders.is_test)].copy()
    refunds["base_order_id"]=refunds.order_id.str.replace(r"-R$","",regex=True)
    refunds["refund_gmv"]=refunds.gmv.abs()
    rb=refunds.groupby("base_order_id").refund_gmv.sum()
    d=orders[(orders.status=="DELIVERED")&(~orders.is_test)].copy()
    d["refund_gmv"]=d.order_id.map(rb).fillna(0)
    d=d[d.created_ist>=pd.Timestamp("2026-09-28")].copy()
    d["hour"]=d.created_ist.dt.hour; d["band"]=np.where(d.hour<4,"Night","Day")
    d["net_gmv"]=d.gmv-d.refund_gmv
    d["net_revenue"]=sheet["gross_margin_on_goods"]*(d.gmv-d.discount-d.refund_gmv)+d.delivery_fee
    d["rider_cost"]=d.hour.map(costs.set_index("hour").rider_cost_per_order)
    d["packaging_cost"]=sheet["packaging_cost_per_order"]
    d["variable_cost"]=d.rider_cost+d.packaging_cost
    days=(d.created_ist.max().normalize()-pd.Timestamp("2026-09-28")).days+1
    store_cost=stores.groupby("city").night_enabled.sum()*days*sheet["night_store_cost_per_store_per_night_inr"]
    night_counts=d[d.band=="Night"].groupby("city_clean").size()
    d["fixed_store_cost_alloc"]=np.where(d.band=="Night",d.city_clean.map(store_cost)/d.city_clean.map(night_counts),0)
    d["contribution_margin"]=d.net_revenue-d.variable_cost-d.fixed_store_cost_alloc
    d.to_csv(out/"cleaned_delivered_orders_since_launch.csv",index=False)
    d.groupby("city_clean").agg(gmv=("gmv","sum"),refund_gmv=("refund_gmv","sum"),net_gmv=("net_gmv","sum")).sort_values("net_gmv",ascending=False).to_csv(out/"net_gmv_by_city.csv")
    d.groupby("band").agg(orders=("order_id","size"),cm=("contribution_margin","sum")).assign(cm_per_order=lambda x:x.cm/x.orders).to_csv(out/"margin_by_band.csv")
    d[d.band=="Night"].groupby("city_clean").agg(orders=("order_id","size"),cm=("contribution_margin","sum")).assign(cm_per_order=lambda x:x.cm/x.orders).to_csv(out/"night_city_margin.csv")
    d.groupby(["city_clean","hour"]).agg(orders=("order_id","size"),cm=("contribution_margin","sum")).assign(cm_per_order=lambda x:x.cm/x.orders).to_csv(out/"hourly_city_margin.csv")
    print("Delivered all weeks:",len(orders[(orders.status=="DELIVERED")&(~orders.is_test)]))
    print("Since launch:",len(d),"night share:",round((d.band=="Night").mean()*100,2))
    print("CM/order:",(d.groupby("band").contribution_margin.sum()/d.groupby("band").size()).round(2).to_dict())
if __name__=="__main__":
    p=argparse.ArgumentParser(); p.add_argument("--zip",default="data/zippto_night_owl_v1.1.zip"); p.add_argument("--out",default="outputs")
    a=p.parse_args(); run(a.zip,a.out)
