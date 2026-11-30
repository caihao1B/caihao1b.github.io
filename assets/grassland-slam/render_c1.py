"""Build the public C1 visualizations from a full AG-LOAM experiment output."""
import argparse
import csv
import hashlib
import json
import subprocess
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
import numpy as np
from PIL import Image, ImageDraw, ImageFont


FPS, START, STOP = 10, 106.0, 130.0
SIZE = (1120, 630)
TEAL, AMBER, INK, MUTED = "#007c76", "#bf6c18", "#183433", "#526460"
BG, CLOUD, PICKS = "#102b32", "#56777d", "#7aefc6"


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def trajectory(rows, group):
    return np.asarray([[float(row[group+"_x_m"]), float(row[group+"_y_m"])] for row in rows])


def overview(study, rows, font, out):
    font_manager.fontManager.addfont(font)
    plt.rcParams.update({"font.family": font_manager.FontProperties(fname=font).get_name(),
                         "axes.unicode_minus": False, "font.size": 13, "axes.labelcolor": INK,
                         "xtick.color": MUTED, "ytick.color": MUTED, "axes.edgecolor":"#c2d1cb"})
    fig, (legend_ax, path_ax, residual_ax) = plt.subplots(3, 1, figsize=(9.7, 6.85),
        gridspec_kw={"height_ratios":[.12,1.05,1]}, layout="constrained")
    times = np.asarray([float(row["seconds"]) for row in rows])
    held = np.asarray([row["role"]=="evaluation" for row in rows])
    truth = trajectory(rows, "ref")
    expected = json.loads((study/"rtk/results/metrics.json").read_text())["primary_fixed_quality"]
    fig.suptitle("农田行间定位  /  几何选点与 RTK 天线参考", color=INK, fontsize=20, weight="bold")
    path_ax.plot(*truth.T, color="#253e52", linewidth=2.7, label="RTK 天线参考")
    result = {}
    for key, label, color in [("uniform","同预算空间采样",AMBER),("geometry","几何选点",TEAL),
                              ("valid","全量回波","#8c9198")]:
        points = trajectory(rows, key)
        differences = np.linalg.norm(points-truth, axis=1)
        recorded = np.asarray([float(row[key+"_residual_m"]) for row in rows])
        np.testing.assert_allclose(differences, recorded, atol=1e-10, rtol=0)
        rms = float(np.sqrt(np.mean(differences[held]**2)))
        np.testing.assert_allclose(rms, expected[key]["heldout_horizontal_difference"]["rmse_m"], atol=1e-10)
        result[key] = rms
        if key != "valid":
            path_ax.plot(*points.T, lw=1.45, color=color, label=label, ls="--" if key=="uniform" else "-")
            residual_ax.plot(times[held], differences[held], color=color, lw=1.1, label=label)
    path_ax.set(xlabel="局部东向距离（m）", ylabel="局部北向距离（m）", aspect="equal")
    handles, labels = path_ax.get_legend_handles_labels()
    legend_ax.axis("off")
    legend_ax.legend(handles, labels, loc="center", ncol=3, frameon=False, fontsize=12)
    for ax in (path_ax,residual_ax):
        ax.spines[["top","right"]].set_visible(False)
        ax.grid(color="#d9e2df", alpha=.8, linewidth=.7)
        ax.set_axisbelow(True)
    residual_ax.axvspan(0,60,color="#e2ebe6",zorder=-1)
    residual_ax.axvline(60,color=MUTED,lw=1,ls="--")
    residual_ax.text(30,.55,"起始对齐\n尺度固定为 1",color=MUTED,ha="center",fontsize=12)
    residual_ax.set(xlabel="序列时间（s）",ylabel="水平位置差（m）",xlim=(0,240),ylim=(0,2.1))
    residual_ax.set_title("后续时段评价 · 天线参考与估计轨迹的水平距离",loc="left",fontsize=13,color=INK)
    fig.savefig(out/"c1-rtk-evaluation.png",dpi=150,facecolor="white")
    plt.close(fig)
    return {"fit_pairs":int((~held).sum()),"evaluation_pairs":int(held.sum()),
            "heldout_rmse_m":result,"equal_budget_rmse_reduction_cm":100*(result["uniform"]-result["geometry"])}


def cloud_screen(points):
    angle = .67
    c,s = np.cos(angle),np.sin(angle)
    u = c*points[:,0] - s*points[:,1]
    v = .60*(s*points[:,0] + c*points[:,1]) + .80*points[:,2]
    uv = np.column_stack([357+u*21,247-v*21]).astype(int)
    ids = np.all((uv >= 0) & (uv < [714,439]),axis=1)
    return uv[ids]


def cloud_image(xyz, valid, selected):
    arr = np.zeros((439,714,3),dtype=np.uint8); arr[:]=[16,43,50]
    for ids, color, size in [(valid,(85,119,127),1),(selected,(122,239,198),2)]:
        uv=cloud_screen(xyz[ids])
        for dy in range(size):
            for dx in range(size):
                xy=uv+[dx,dy];ok=np.all(xy<[714,439],axis=1);arr[xy[ok,1],xy[ok,0]]=color
    return Image.fromarray(arr)


def video(study, rows, font, ffmpeg, out):
    fonts={s:ImageFont.truetype(str(font),s) for s in (15,18,20,25,30)}
    stamps=np.asarray([float(r["seconds"]) for r in rows]); indices=np.searchsorted(stamps,
                  np.arange(START,STOP,1/FPS),side="right")-1
    first,last=int(indices[0]),int(indices[-1]); nframes=len(indices)
    indexes=np.arange(first,last+1)
    ref,geom=(trajectory(rows,k)[indexes] for k in ("ref","geometry"))
    union=np.vstack([ref,geom]);center=(union.min(0)+union.max(0))/2
    scale=min(286/max(1,float(np.ptp(union[:,0]))),318/max(1,float(np.ptp(union[:,1]))))
    def map_xy(points):
        return [(int(x),int(y)) for x,y in ((points-center)*[scale,-scale]+[917,336])]
    map_ref,map_geom=map_xy(ref),map_xy(geom)
    plate=Image.new("RGB",SIZE,"#f4f7f3");d=ImageDraw.Draw(plate)
    d.text((24,17),"农田实测：几何选点与激光里程计",font=fonts[30],fill=INK)
    d.text((25,63),"AG-LOAM C1   /   连续转向片段",font=fonts[18],fill=MUTED)
    d.text((24,99),"斜俯视  ·  当前扫描",font=fonts[20],fill=INK)
    d.text((763,99),"局部平面轨迹  ·  北向上",font=fonts[20],fill=INK)
    d.rounded_rectangle((756,133,1097,572),radius=8,fill="#fbfcfa",outline="#becfc6")
    for k in np.arange(np.floor(union.min(0)[0]/2)*2-6,union.max(0)[0]+6,2):
        x=map_xy(np.array([[k,0]]))[0][0]
        if 758<x<1095:d.line((x,135,x,570),fill="#dfe8e1",width=1)
    for k in np.arange(np.floor(union.min(0)[1]/2)*2-6,union.max(0)[1]+6,2):
        y=map_xy(np.array([[0,k]]))[0][1]
        if 135<y<570:d.line((759,y,1094,y),fill="#dfe8e1",width=1)
    d.text((764,538),"2 m",fill=MUTED,font=fonts[15]);d.line((764,534,764+scale*2,534),fill=MUTED,width=2)
    for x,col,name in [(26,CLOUD,"有效回波"),(172,"#138567","几何选点"),(765,TEAL,"激光轨迹"),(917,AMBER,"RTK 参考")]:
        d.ellipse((x,597,x+10,607),fill=col);d.text((x+18,587),name,font=fonts[18],fill=INK)
    mp4=out/"c1-feature-motion.mp4"
    encode=[str(ffmpeg),"-hide_banner","-loglevel","error","-y","-f","rawvideo","-pix_fmt","rgb24",
            "-s","1120x630","-r",str(FPS),"-i","pipe:0","-an","-c:v","libx264","-crf","22",
            "-pix_fmt","yuv420p","-movflags","+faststart",str(mp4)]
    proc=subprocess.Popen(encode,stdin=subprocess.PIPE)
    ids=[]
    try:
        for n,i in enumerate(indices):
            row=rows[i];ordinal=int(row["ordinal"])
            with np.load(study/"frontend/cache"/f"{ordinal:05d}.npz",allow_pickle=False) as scan:
                assert int(scan["header_ns"])==int(row["scan_header_ns"]) and int(scan["ordinal"])==ordinal
                assert len(scan["uniform"])==len(scan["geometry"]) and np.isin(scan["geometry"],scan["valid"]).all()
                im=plate.copy()
                im.paste(cloud_image(scan["xyz"],scan["valid"],scan["geometry"]),(23,133))
            draw=ImageDraw.Draw(im)
            for path,col,marker in [(map_geom,TEAL,"o"),(map_ref,AMBER,"s")]:
                pts=path[:i-first+1]
                if len(pts)>1:draw.line(pts,fill=col,width=4,joint="curve")
                x,y=pts[-1];bounds=(x-5,y-5,x+5,y+5)
                if marker=="s":draw.rectangle(bounds,fill=col,outline="white",width=1)
                else:draw.ellipse(bounds,fill=col,outline="white",width=1)
            draw.text((970,36),f"{START+n/FPS:.1f} s",font=fonts[25],fill=MUTED)
            if n==int(16.5*FPS):im.save(out/"c1-feature-motion.jpg",quality=91)
            proc.stdin.write(im.tobytes());ids.append(ordinal)
    finally:
        proc.stdin.close()
        code=proc.wait()
    if code:raise RuntimeError("Video encoding failed")
    check=subprocess.run([str(ffmpeg),"-hide_banner","-loglevel","error","-i",str(mp4),"-f","framemd5","-"],
                         capture_output=True,text=True,check=True)
    hashes=[l for l in check.stdout.splitlines() if l.startswith("0,")]
    assert len(hashes)==nframes
    return {"clip_start_s":START,"clip_end_exclusive_s":STOP,"fps":FPS,"rendered_frames":nframes,
            "fully_decoded_frames":len(hashes),"different_raw_scans":len(set(ids)),
            "ordinals_first_last":[ids[0],ids[-1]],"trajectory_context":"laser-only KISS with geometry input vs external RTK antenna; local metric axes"}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("study","font","ffmpeg","out"):parser.add_argument("--"+name,type=Path,required=True)
    args=parser.parse_args();args.out.mkdir(parents=True,exist_ok=True)
    data=args.study/"rtk/results/paired_positions.csv"
    with data.open(encoding="utf8") as stream:rows=list(csv.DictReader(stream))
    receipt={"dataset":"AG-LOAM C1 / UCR Robotics","data_license":"CC BY-SA 4.0","source_csv_sha256":sha(data)}
    receipt["scoring"]=overview(args.study,rows,args.font,args.out)
    receipt["video"]=video(args.study,rows,args.font,args.ffmpeg,args.out)
    receipt["assets"]={name:sha(args.out/name) for name in ["c1-feature-motion.mp4","c1-feature-motion.jpg","c1-rtk-evaluation.png"]}
    (args.out/"c1-visual-verification.json").write_text(json.dumps(receipt,indent=2),encoding="utf8")
    print(json.dumps(receipt["video"]))


if __name__=="__main__":main()
