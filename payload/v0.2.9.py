from pathlib import Path
import sys
root=Path(sys.argv[1] if len(sys.argv)>1 else '.')
base=root/'app/src/main/java/tw/propertylens/app'
def edit(p,a,b):
    s=p.read_text(encoding='utf-8')
    if s.count(a)!=1: raise RuntimeError(f'{p}: match count {s.count(a)} for {a[:120]}')
    p.write_text(s.replace(a,b,1),encoding='utf-8')
def section(p,a,b,new):
    s=p.read_text(encoding='utf-8'); i=s.index(a);j=s.index(b,i+len(a));p.write_text(s[:i]+new+'\n'+s[j:],encoding='utf-8')
(base/'RadiusMath.java').write_text('''package tw.propertylens.app;
import java.util.*;
/** Strict 500 m circle around measured GPS, independent of camera heading. */
public final class RadiusMath {
    public static final double METERS=500, MAX_ACCURACY=50;
    public static boolean validFix(double accuracy,long age){return Double.isFinite(accuracy)&&accuracy>0&&accuracy<=MAX_ACCURACY&&age>=0&&age<=DirectionMath.MAX_FIX_AGE_MS;}
    public static double distance(double a,double o,double b,double p){
        if(!DirectionMath.taiwan(a,o)||!DirectionMath.taiwan(b,p))return Double.POSITIVE_INFINITY;
        double x=Math.sin(Math.toRadians(b-a)/2),y=Math.sin(Math.toRadians(p-o)/2);
        double h=x*x+Math.cos(Math.toRadians(a))*Math.cos(Math.toRadians(b))*y*y;
        return 2*DirectionMath.R*Math.asin(Math.sqrt(Math.max(0,Math.min(1,h))));
    }
    public static String key(String district,String house){return AddressKey.normalize(district)+"|"+house;}
    public static final class Index {
        public final Map<String,Double> distanceByAddress=new HashMap<>();
        public final SortedSet<String> districts=new TreeSet<>();
        public final List<DirectionMath.Point> points=new ArrayList<>();
        public Index(List<DirectionMath.Point> input,double a,double o){
            for(DirectionMath.Point p:input){if(!AddressKey.isTaichung(p.city)||!AddressPointCsv.isTaichungDistrict(p.district))continue;
                double d=distance(a,o,p.lat,p.lon);if(d>METERS)continue;
                String key=key(p.district,p.house);if(distanceByAddress.containsKey(key))continue;
                distanceByAddress.put(key,d);districts.add(p.district);points.add(p);}
            points.sort(Comparator.comparingDouble(p->distanceByAddress.get(key(p.district,p.house))));
        }
        public Double lookup(String district,String house){return distanceByAddress.get(key(district,house));}
        public Double listing(SaleListing l){if(!AddressKey.isTaichung(l.city)||!districts.contains(l.district)||AddressKey.outsideCityAddress(l.address))return null;AddressKey.Key k=AddressKey.parse(l.address,l.city,l.district);return k==null?null:lookup(l.district,k.house);}
    }
}
''',encoding='utf-8')
p=base/'AddressPointStore.java'
edit(p,'    public List<DirectionMath.Point> nearby(double lat,double lon){','''    public List<DirectionMath.Point> within500(double lat,double lon){
        ArrayList<DirectionMath.Point> points=new ArrayList<>();if(!AddressKey.taichungBox(lat,lon))return points;
        double dy=501*180/(Math.PI*DirectionMath.R),dx=dy/Math.cos(Math.toRadians(Math.abs(lat)+dy));
        String[] args={Double.toString(lat-dy),Double.toString(lat+dy),Double.toString(lon-dx),Double.toString(lon+dx)};
        try(Cursor c=getReadableDatabase().rawQuery("SELECT city,district,house,lat,lon,source FROM points WHERE city='台中市' AND lat BETWEEN ? AND ? AND lon BETWEEN ? AND ?",args)){
            while(c.moveToNext())if(RadiusMath.distance(lat,lon,c.getDouble(3),c.getDouble(4))<=RadiusMath.METERS)points.add(new DirectionMath.Point(c.getString(0),c.getString(1),c.getString(2),c.getDouble(3),c.getDouble(4),c.getString(5)));
        }return points;
    }
    public List<DirectionMath.Point> nearby(double lat,double lon){''')
p=base/'TransactionStore.java'
edit(p,'public double total,unit,sqm; public boolean carIncluded;','public double total,unit,sqm,distance; public boolean carIncluded;')
edit(p,'    public String coverage(){','''    /** Join exact normalized door numbers to the verified local circle; no road/district approximations. */
    public Result queryRadius(RadiusMath.Index index){
        Result r=new Result();ArrayList<Double> comparable=new ArrayList<>();SQLiteDatabase db=getReadableDatabase();
        for(String d:index.districts)try(Cursor c=db.rawQuery("SELECT house,address,sold,total,unit,sqm,floor,type,car_included,note FROM sales WHERE city=? AND district=?",new String[]{AddressKey.TARGET_CITY,d})){
            while(c.moveToNext()){Double dist=index.lookup(d,c.getString(0));if(dist==null)continue;
                Sale s=new Sale();s.distance=dist;s.address=AddressKey.TARGET_CITY+d+c.getString(0);s.date=c.getString(2);s.total=c.getDouble(3);s.unit=c.getDouble(4);s.sqm=c.getDouble(5);s.floor=c.getString(6);s.type=c.getString(7);s.carIncluded=c.getInt(8)==1;s.note=c.getString(9);
                if(r.count==0||s.date.compareTo(r.newest)>0)r.newest=s.date;if(r.count==0||s.date.compareTo(r.oldest)<0)r.oldest=s.date;r.count++;if(!s.carIncluded&&s.unit>0)comparable.add(PriceMath.wanPerPing(s.unit));r.rows.add(s);
            }
        }
        r.rows.sort(Comparator.comparingDouble((Sale s)->s.distance).thenComparing(s->s.date,Comparator.reverseOrder()));r.comparable=comparable.size();r.median=PriceMath.median(comparable);return r;
    }
    public String coverage(){''')
p=base/'MainActivity.java'
edit(p,'    private boolean listingPending=false;private long listingNextAt=0;', '''    private boolean listingPending=false;private long listingNextAt=0;
    private RadiusMath.Index radiusIndex;private TransactionStore.Result radiusSales;private List<SaleListing> radiusListings=Collections.emptyList();private long nextRadiusAt=0;
''')
for a,b in [
('街景定位  /  實價登錄  /  待售開價','500公尺生活圈  /  實價登錄  /  待售開價'),
('街景式定位準備中…請將鏡頭對準建物','正在準備附近500公尺房價…'),
('對準建物後自動查詢；來源：ToEstate 站內刊登。','自動查詢半徑500公尺內可核對門牌的待售物件。'),
('directionToggle=button("街景式建物定位",true)','directionToggle=button("附近500公尺",true)'),
('街景模式使用 GPS、方位與 OSM 建物輪廓；門牌辨識不是必要條件。','以手機 GPS 為中心，顯示半徑500公尺內可核對門牌的成交與待售資料。無須辨識門牌或對準建物。'),
('街景式定位以 GPS、方位及 OpenStreetMap 建物輪廓比對，非 Google 街景影像或精確 AR 錨點。圖資 © OpenStreetMap contributors（ODbL）；查詢會傳送約 400 公尺區域中心至 Overpass，並快取及限流。','附近模式以本機台中門牌 GPS 座標計算直線距離，不依賴 OSM 網路或羅盤。無法核對完整門牌的成交及刊登不計入。'),
('if(rotation==null){candidate.setText("手機不支援旋轉向量感測器，請使用門牌辨識");return;}',''),
('directionToggle.setText("結束街景定位");accept.setText("查看成交詳情");accept.setEnabled(false);radar.setVisibility(View.VISIBLE);candidate.setText("街景式定位中…請水平對準建物，不必看到門牌。");','directionToggle.setText("結束附近查詢");accept.setText("查看全部附近成交");accept.setEnabled(false);radar.setVisibility(View.VISIBLE);candidate.setText("正在定位附近500公尺…");nextRadiusAt=0;'),
('directionToggle.setText("街景式建物定位")','directionToggle.setText("附近500公尺")'),
('方向定位需要精確位置權限；可繼續使用門牌辨識。','附近500公尺查詢需要精確位置權限。'),
('directionFix.hasAccuracy()&&DirectionMath.validFix(directionFix.getAccuracy(),fixAge(directionFix))&&Double.isFinite(trueHeading)&&SystemClock.elapsedRealtime()-lastHeadingAt<=2000','directionFix.hasAccuracy()&&RadiusMath.validFix(directionFix.getAccuracy(),fixAge(directionFix))'),
('loc.distanceTo(shownFix)>5','loc.distanceTo(shownFix)>20'),
('if(directionMode&&shownFix!=null)directionUnavailable("方位精度不足，請校準羅盤");',''),
('if(directionMode&&shownFix!=null&&(!Double.isFinite(trueHeading)||Math.abs(DirectionMath.wrap(trueHeading-shownHeading))>12))directionUnavailable("鏡頭已轉向，重新定位中…");',''),
('listingDetail.setOnClickListener(v->showListings());','listingDetail.setOnClickListener(v->{if(directionMode)showRadiusListings();else showListings();});'),
('if(isDestroyed())return;setBusy(false);coverage.setText(info);','if(isDestroyed())return;nextRadiusAt=0;setBusy(false);coverage.setText(info);'),
('pointCount=available;showPointCoverage();','pointCount=available;nextRadiusAt=0;showPointCoverage();'),
('pointBusy=false;pointCount=count;showPointCoverage();','pointBusy=false;pointCount=count;nextRadiusAt=0;showPointCoverage();'),
('pointCount=n;pointBusy=false;pointStatus.setText','pointCount=n;nextRadiusAt=0;pointBusy=false;pointStatus.setText'),
('private void query(boolean street){','private void query(boolean street){\n        if(directionMode)stopDirection(false);'),
('private void startDefaultStreet(){if(started||isDestroyed()||!has(Manifest.permission.CAMERA))return;','private void startDefaultStreet(){if(started||isDestroyed())return;'),
]:edit(p,a,b)
# Camera access is optional; the location permission should still be requested if camera is denied.
edit(p,'else candidate.setText("相機權限未允許，可手動查詢");}else if(request==2)','else {candidate.setText("相機權限未允許，仍可使用附近查詢");startDefaultStreet();}}else if(request==2)')
edit(p,'if(directionMode)clearListingTarget();directionMatches=Collections.emptyList();','if(directionMode){clearListingTarget();clearRadius();}directionMatches=Collections.emptyList();')
edit(p,'private void pauseDirectionLocation(){directionHandler.removeCallbacks(directionTick);','private void pauseDirectionLocation(){directionHandler.removeCallbacks(directionTick);clearRadius();')
section(p,'    private void refreshDirection(){','    private void selectLookup(','''    private void clearRadius(){
        if(radiusIndex!=null||radiusSales!=null){radiusIndex=null;radiusSales=null;radiusListings=Collections.emptyList();resultGeneration++;rows.removeAllViews();headline.setText("附近500公尺・重新定位中");}
        nextRadiusAt=0;
    }
    private void refreshDirection(){
        if(!has(Manifest.permission.ACCESS_FINE_LOCATION)||!locations.isProviderEnabled(LocationManager.GPS_PROVIDER)){directionUnavailable("請開啟精確 GPS 服務");return;}
        if(directionFix==null){directionUnavailable("正在等待 GPS 定位…");return;}
        if(!AddressKey.taichungBox(directionFix.getLatitude(),directionFix.getLongitude())){directionUnavailable("目前位置超出台中服務範圍");return;}
        if(!directionReady()){directionUnavailable(String.format(Locale.TAIWAN,"GPS 精度不足（誤差 %.0f m），請至開闊處。",directionFix.getAccuracy()));return;}
        if(pointCount<=0){directionUnavailable(pointBusy?"正在匯入內建門牌，完成後自動查詢…":"尚無門牌圖資，請檢查資料更新");return;}
        if(directionPending)return;
        long now=SystemClock.elapsedRealtime();if(shownFix!=null&&directionFix.distanceTo(shownFix)<=20&&now<nextRadiusAt){refreshRadiusListings();return;}
        final Location loc=new Location(directionFix);final long epoch=directionEpoch;directionPending=true;
        directionWorker.execute(()->{try{
            final RadiusMath.Index index=new RadiusMath.Index(pointStore.within500(loc.getLatitude(),loc.getLongitude()),loc.getLatitude(),loc.getLongitude());
            final TransactionStore.Result sales=store.queryRadius(index);
            runOnUiThread(()->{directionPending=false;if(isDestroyed()||!directionMode||!resumed||epoch!=directionEpoch)return;
                if(!directionReady()||directionFix.distanceTo(loc)>20){directionUnavailable("位置已移動，重新查詢…");return;}
                shownFix=loc;shownAt=SystemClock.elapsedRealtime();nextRadiusAt=shownAt+10000;radiusIndex=index;radiusSales=sales;
                candidate.setText(String.format(Locale.TAIWAN,"附近500公尺｜%,d 個門牌・%,d 筆成交\\nGPS ±%.0f m｜不需對準建物",index.points.size(),sales.count,loc.getAccuracy()));
                accept.setEnabled(sales.count>0);radar.updateRadius(index.points,loc.getLatitude(),loc.getLongitude());renderRadius(sales);refreshRadiusListings();
            });
        }catch(Exception e){runOnUiThread(()->{directionPending=false;if(!isDestroyed()&&directionMode&&epoch==directionEpoch)directionUnavailable("附近查詢失敗："+safeError(e));});}});
    }
    private String radiusSaleLabel(TransactionStore.Sale s){
        return String.format(Locale.TAIWAN,"%.0f m｜%,.0f 萬元｜%.1f 萬／坪%s\\n%s\\n%s｜%s｜%.1f 坪",s.distance,s.total/10000,PriceMath.wanPerPing(s.unit),s.carIncluded?"（含車位）":"",s.address,s.date,s.floor,s.sqm/3.305785);
    }
    private void renderRadius(TransactionStore.Result r){
        resultGeneration++;rows.removeAllViews();headline.setText("附近500公尺・歷史成交（距離排序）");
        if(r.count==0){margin(rows,text("本機已匯入資料沒有可精確核對的圈內成交；可更新當期資料或下載歷史季度。",14,INK),5);return;}
        margin(rows,text(String.format(Locale.TAIWAN,"%,d 筆成交｜%s\\n%s ～ %s（非完整市場覆蓋）",r.count,Double.isFinite(r.median)?String.format(Locale.TAIWAN,"成交中位數 %.1f 萬／坪",r.median):"無可比較單價",r.oldest,r.newest),14,GREEN),5);
        for(int i=0;i<Math.min(20,r.rows.size());i++){TextView item=text(radiusSaleLabel(r.rows.get(i)),14,INK);item.setPadding(dp(12),dp(8),dp(12),dp(8));item.setBackground(bg(Color.WHITE,9));margin(rows,item,5);}
        if(r.rows.size()>20){Button more=button("查看全部 "+r.count+" 筆成交",false);more.setOnClickListener(v->chooseDirection());margin(rows,more,6);}
    }
    private void chooseDirection(){
        if(!directionReady()||shownFix==null||directionFix.distanceTo(shownFix)>20||radiusSales==null){directionUnavailable("定位結果已失效，重新查詢…");return;}
        String[] labels=new String[radiusSales.rows.size()];for(int i=0;i<labels.length;i++)labels[i]=radiusSaleLabel(radiusSales.rows.get(i));
        new android.app.AlertDialog.Builder(this).setTitle("500公尺內成交・直線距離").setItems(labels,(d,i)->{}).setNegativeButton("關閉",null).show();
    }
    private void refreshRadiusListings(){
        if(radiusIndex==null||!directionMode||isDestroyed())return;
        long now=System.currentTimeMillis();List<SaleListing> matches=new ArrayList<>();Set<String> seen=new HashSet<>();String next=null;int ok=0,failed=0,pending=0;
        for(String d:radiusIndex.districts){String k=AddressKey.TARGET_CITY+"|"+d;ListingSource.Result r=listingCache.get(k);
            if(r==null||now-r.at>=(r.ok?900000:120000)){if(next==null)next=d;pending++;continue;}
            if(!r.ok){failed++;continue;}ok++;for(SaleListing l:r.rows)if(radiusIndex.listing(l)!=null&&seen.add(l.id))matches.add(l);
        }
        matches.sort(Comparator.comparingDouble(l->radiusIndex.listing(l)));radiusListings=matches;
        listingSummary.setText((matches.isEmpty()?"目前沒有可核對到圈內門牌的刊登。":String.format(Locale.TAIWAN,"500公尺內 %,d 筆待售｜%s",matches.size(),SaleListing.range(matches)))+"\\nToEstate 開價非成交價｜已查 "+ok+" 區、失敗 "+failed+" 區、待查 "+pending+" 區\\n未揭露門牌的刊登不計入；不代表市場無物件。");listingDetail.setEnabled(!matches.isEmpty());
        if(next==null||listingPending||now<listingNextAt)return;
        android.content.SharedPreferences prefs=getSharedPreferences(PREF,0);String day=LocalDate.now().toString();int count=day.equals(prefs.getString("listing_day",""))?prefs.getInt("listing_count",0):0;
        if(count>=40){listingSummary.append("\\n今日來源查詢上限已達。");return;}
        final String district=next;prefs.edit().putString("listing_day",day).putInt("listing_count",count+1).apply();listingPending=true;listingNextAt=now+60000;
        listingWorker.execute(()->{ListingSource.Result r=listingSource.fetch(AddressKey.TARGET_CITY,district);runOnUiThread(()->{if(isDestroyed())return;listingPending=false;if(listingCache.size()>=24)listingCache.remove(listingCache.keySet().iterator().next());listingCache.put(AddressKey.TARGET_CITY+"|"+district,r);if(directionMode)refreshRadiusListings();else if(listingTarget!=null)updateListingTarget(listingTarget);});});
    }
    private void showRadiusListings(){
        if(radiusIndex==null||!directionReady()||shownFix==null||directionFix.distanceTo(shownFix)>20)return;
        final List<SaleListing> items=new ArrayList<>(radiusListings);String[] labels=new String[items.size()];for(int i=0;i<items.size();i++){SaleListing l=items.get(i);labels[i]=String.format(Locale.TAIWAN,"%.0f m｜%s 萬元\\n%s\\n%s",radiusIndex.listing(l),SaleListing.wan(l.priceYuan),l.title,l.address);}
        if(!items.isEmpty())new android.app.AlertDialog.Builder(this).setTitle("500公尺內待售・點選原始刊登").setItems(labels,(d,i)->{try{startActivity(new Intent(Intent.ACTION_VIEW,Uri.parse(items.get(i).url)));}catch(Exception ignored){}}).setNegativeButton("關閉",null).show();
    }
''')
section(p,'    private class StreetRadar extends View {','    private class Reticle extends View', '''    private class StreetRadar extends View {
        private final Paint p=new Paint(Paint.ANTI_ALIAS_FLAG);private List<DirectionMath.Point> points=Collections.emptyList();private double lat,lon;
        StreetRadar(Context c){super(c);setImportantForAccessibility(IMPORTANT_FOR_ACCESSIBILITY_NO);}
        void clear(){points=Collections.emptyList();invalidate();}
        void updateRadius(List<DirectionMath.Point> pts,double a,double o){points=pts;lat=a;lon=o;invalidate();}
        @Override protected void onDraw(Canvas c){super.onDraw(c);float cx=getWidth()/2f,cy=getHeight()/2f,r=Math.min(cx,cy)-dp(8),scale=r/(float)RadiusMath.METERS;
            p.setStyle(Paint.Style.FILL);p.setColor(0xe51b3030);c.drawRoundRect(0,0,getWidth(),getHeight(),dp(8),dp(8),p);
            p.setColor(0xffa3e7c3);p.setStyle(Paint.Style.STROKE);p.setStrokeWidth(dp(1));c.drawCircle(cx,cy,r,p);c.drawCircle(cx,cy,r/2,p);p.setStyle(Paint.Style.FILL);p.setColor(MINT);
            for(DirectionMath.Point pt:points){double d=RadiusMath.distance(lat,lon,pt.lat,pt.lon);if(d>RadiusMath.METERS)continue;double b=Math.toRadians(DirectionMath.bearing(lat,lon,pt.lat,pt.lon));c.drawCircle(cx+(float)(d*Math.sin(b))*scale,cy-(float)(d*Math.cos(b))*scale,dp(1),p);}
            p.setColor(Color.WHITE);c.drawCircle(cx,cy,dp(3),p);p.setTextSize(dp(9));c.drawText("N",cx-dp(3),dp(9),p);c.drawText("500m",dp(4),getHeight()-dp(4),p);
        }
    }
''')
# Prevent a previously in-flight manual listing query from overwriting radius results.
edit(p,'if(listingTarget!=null&&listingDistrict(listingTarget).equals(districtKey))renderListings(listingTarget,r);else if(listingTarget!=null)updateListingTarget(listingTarget);','if(directionMode)refreshRadiusListings();else if(listingTarget!=null&&listingDistrict(listingTarget).equals(districtKey))renderListings(listingTarget,r);else if(listingTarget!=null)updateListingTarget(listingTarget);')
# All marker/price data is local, with no heading gate.
edit(root/'app/build.gradle',"versionCode 10\n        versionName '0.2.8'","versionCode 11\n        versionName '0.2.9'")
edit(root/'tests/run.sh','BuildingMath,SaleListing}.java','BuildingMath,SaleListing,RadiusMath}.java')
edit(root/'tests/CoreTests.java','        System.out.println("ALL "+tests+" TESTS PASSED (pure Java; not Android device tests)");','''        double delta=500.0/DirectionMath.R*180/Math.PI;
        DirectionMath.Point south500=new DirectionMath.Point("台中市","大里區","測試路10號",a-delta*.99,o,"test");
        DirectionMath.Point north501=new DirectionMath.Point("台中市","大里區","測試路11號",a+delta*1.002,o,"test");
        DirectionMath.Point east400=new DirectionMath.Point("台中市","太平區","測試路12號",a,o+delta*.8/Math.cos(Math.toRadians(a)),"test");
        DirectionMath.Point diagonalOutside=new DirectionMath.Point("台中市","大里區","測試路13號",a+delta*.8,o+delta*.8/Math.cos(Math.toRadians(a)),"test");
        DirectionMath.Point foreign=new DirectionMath.Point("桃園市","桃園區","測試路14號",a,o,"test");
        RadiusMath.Index ri=new RadiusMath.Index(Arrays.asList(south500,north501,east400,diagonalOutside,foreign,south500),a,o);
        ok(ri.points.size()==2&&ri.lookup("大里區","測試路10號")<500,"500m full circle, south included and duplicates removed");
        ok(ri.lookup("大里區","測試路11號")==null,"501m excluded");
        ok(ri.lookup("大里區","測試路13號")==null,"bounding-box corners excluded");
        ok(ri.districts.size()==2&&ri.districts.contains("太平區"),"cross-district radius");
        ok(ri.points.get(0)==east400,"distance ordering");
        ok(ri.listing(listing)!=null,"listing exact in-radius address");
        SaleListing missing=new SaleListing("2","test","台中市","大里區","測試路","https://toestate.tw/listing/2","",10000000,30);
        ok(ri.listing(missing)==null,"unlocated street-only listing excluded");
        ok(RadiusMath.validFix(45,5000)&&!RadiusMath.validFix(51,5000)&&!RadiusMath.validFix(10,16000),"radius fix accuracy and freshness without heading");
        System.out.println("ALL "+tests+" TESTS PASSED (pure Java; not Android device tests)");''')
with (root/'README.md').open('a',encoding='utf-8') as f:f.write('\n## v0.2.9\n以 GPS 為中心 500 公尺直線半徑（360 度），不再需要方向或 OSM 查詢。只顯示可核對圈內門牌的本機成交與 ToEstate 待售，距離排序，跨行政區支援。未核對地址不顯示，位置誤差上限 50m；移動逾20m 或10秒刷新。\n')
# Avoid competing camera/location permission dialogs during initial onResume.
edit(p,'if(directionMode)startDirectionLocation();else startDefaultStreet();','if(directionMode)startDirectionLocation();else if(has(Manifest.permission.CAMERA))startDefaultStreet();')
edit(p,'scanning=false;ocrCandidate="";previousCandidate="";consecutive=0;directionMode=true;','scanning=false;ocrCandidate="";previousCandidate="";consecutive=0;clearListingTarget();resultGeneration++;rows.removeAllViews();headline.setText("正在查詢附近500公尺");directionMode=true;')
# Reject mismatched APK packaging before uploading a claimed embedded database.
(root/'tools/verify_apk_seed.py').write_text('''import gzip, hashlib, sys, zipfile
from pathlib import Path

apk=Path(sys.argv[1]); assets=Path(sys.argv[2]); names=("taichung_seed.csv.gz","taichung_seed.properties")
with zipfile.ZipFile(apk) as z:
    for n in names:
        path=assets/n
        original=path.read_bytes()
        packaged=z.read("assets/"+n)
        if original!=packaged: raise SystemExit("Packaged seed mismatch: "+n)
    meta=dict(line.split("=",1) for line in z.read("assets/"+names[1]).decode("ascii").splitlines() if "=" in line)
    content=z.read("assets/"+names[0])
    if hashlib.sha256(content).hexdigest()!=meta["sha256"]: raise SystemExit("Packaged seed SHA-256 mismatch")
    if int(meta["districts"])!=29 or int(meta["rows"])<500000: raise SystemExit("Packaged seed coverage insufficient")
    with gzip.GzipFile(fileobj=__import__("io").BytesIO(content)) as f:
        if f.readline().strip()!=b"city,district,address,latitude,longitude": raise SystemExit("Invalid bundled CSV header")
        if sum(1 for _ in f)!=int(meta["rows"]): raise SystemExit("Packaged CSV row count mismatch")
    print("PACKAGED SEED VERIFIED",meta["month"],meta["rows"],meta["districts"],meta["sha256"])
''',encoding='utf-8')
