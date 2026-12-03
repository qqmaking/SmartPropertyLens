from pathlib import Path
import sys
root=Path(sys.argv[1] if len(sys.argv)>1 else '.')

def edit(rel,pairs):
    p=root/rel
    s=p.read_text(encoding='utf-8')
    for a,b in pairs:
        if s.count(a)!=1: raise RuntimeError(f'{rel}: expected one match for {a!r}, got {s.count(a)}')
        s=s.replace(a,b,1)
    p.write_text(s,encoding='utf-8')

base='app/src/main/java/tw/propertylens/app/'
edit(base+'AddressPointCsv.java',[
    ('if(!code.matches("66000[0-9]{3}"))return null;\n        int v=Integer.parseInt(code.substring(5));if(v%10!=0)return null;int i=v/10-1;',
     'int i;\n        // Government seven-digit GIS town code: 6600100 (Central) through 6602900 (Heping).\n        if(code.matches("660[0-9]{2}00"))i=Integer.parseInt(code.substring(3,5))-1;\n        else if(code.matches("66000[0-9]{3}")){int v=Integer.parseInt(code.substring(5));if(v%10!=0)return null;i=v/10-1;}\n        else return null;'),
    ('.replace("_","").replace("(","")','.replace("_","").replace("、","").replace("·","").replace(",","").replace("(","")'),
    ('s.equalsIgnoreCase("None")||s.equals("-")','s.equalsIgnoreCase("None")||s.equalsIgnoreCase("NaN")||s.equalsIgnoreCase("NIL")||s.equals("-")')])
edit('tests/CoreTests.java',[
    ('        ok(AddressPointCsv.region("68000010")==null,"Taoyuan excluded by Taichung-only parser");',
     '''        String[] officialDistricts={"中區","東區","南區","西區","北區","西屯區","南屯區","北屯區","豐原區","東勢區","大甲區","清水區","沙鹿區","梧棲區","后里區","神岡區","潭子區","大雅區","新社區","石岡區","外埔區","大安區","烏日區","大肚區","龍井區","霧峰區","太平區","大里區","和平區"};
        for(int i=1;i<=29;i++){String code=String.format(Locale.ROOT,"660%02d00",i);String[] reg=AddressPointCsv.region(code);ok(reg!=null&&reg[1].equals(officialDistricts[i-1]),"official GIS code "+code);}
        ok(AddressPointCsv.region("6600000")==null&&AddressPointCsv.region("6603000")==null&&AddressPointCsv.region("6602801")==null&&AddressPointCsv.region("6800100")==null,"reject invalid seven-digit town codes");
        AddressPointCsv actualGIS=new AddressPointCsv(Arrays.asList("省市縣市代碼","鄉鎮市區代碼","村里","鄰","街、路段","地區","巷","弄","號","TWD97橫坐標","TWD97縱坐標","WGS84經度","WGS84緯度"));
        DirectionMath.Point realSchema=actualGIS.parse(Arrays.asList("66","6602800","測試里","1","測試路","","NaN","NULL","10號","210000","2670000","120.60643841","24.13472646"),"synthetic official schema");
        ok(realSchema!=null&&realSchema.district.equals("大里區")&&realSchema.house.equals("測試路10號")&&AddressPointCsv.TAG_WGS.equals(realSchema.coordinateKind),"exact observed 13-column GIS header and seven-digit region");
        ok(actualGIS.parse(Arrays.asList("68","6602800","測試里","1","測試路","","","","10號","210000","2670000","120.60643841","24.13472646"),"test")==null,"reject inconsistent city and town");
        ok(AddressPointCsv.region("68000010")==null,"Taoyuan excluded by Taichung-only parser");''')])
edit('app/build.gradle',[("versionCode 9\n        versionName '0.2.7'","versionCode 10\n        versionName '0.2.8'")])
edit(base+'AddressAutoSync.java',[("SmartPropertyLens/0.2.7","SmartPropertyLens/0.2.8")])
edit('tools/fetch_taichung_seed.py',[("SmartPropertyLens/0.2.7","SmartPropertyLens/0.2.8")])
p=root/'README.md'
s=p.read_text(encoding='utf-8').replace('# 實價透視 AR v0.2.7','# 實價透視 AR v0.2.8',1)
s+='\n- v0.2.8：依實際雲端 CSV 診斷支援官方七碼行政區代碼（6600100 至 6602900），辨識實際道路欄名「街、路段」；保留原驗收門檻及雙座標驗證。仍須完整圖資、APK 與實機驗收。\n'
p.write_text(s,encoding='utf-8')
