let token=localStorage.getItem("ql_token"), role="", soldiers=[], trainings=[];
const $=id=>document.getElementById(id);
const today=new Date().toISOString().slice(0,10); $("attDate").value=today;
function toast(s){$("toast").textContent=s;$("toast").style.display="block";setTimeout(()=>$("toast").style.display="none",2800)}
async function api(path,opts={}){opts.headers={...(opts.headers||{}),...(token?{Authorization:"Bearer "+token}:{})};if(opts.body){opts.headers["Content-Type"]="application/json"}let r=await fetch("/api"+path,opts);let d=await r.json().catch(()=>({}));if(r.status===401 && path!=="/login"){logout();throw Error(d.detail||"Phiên đăng nhập hết hạn")}if(!r.ok)throw Error(d.detail||"Có lỗi xảy ra");return d}
function logout(){token=null;localStorage.removeItem("ql_token");$("app").hidden=true;$("login").hidden=false}
async function start(){
 if(!token)return;
 // Xac thuc truoc; neu hop le thi hien giao dien ngay.
 let me;
 try{me=await api("/me")}catch(e){logout();$("loginError").textContent="Không xác thực được: "+e.message;return}
 role=me.role;
 $("who").textContent=me.username+" ("+role+")";
 $("login").hidden=true;
 $("app").hidden=false;
 // Loi tai du lieu khong duoc day nguoi dung tro lai trang dang nhap.
 try{await refreshAll();$("loginError").textContent=""}
 catch(e){toast("Đã đăng nhập, nhưng tải dữ liệu bị lỗi: "+e.message);console.error("Lỗi tải dữ liệu sau đăng nhập:",e)}
}
$("loginForm").onsubmit=async e=>{e.preventDefault();try{let d=await api("/login",{method:"POST",body:JSON.stringify({username:$("username").value,password:$("password").value})});token=d.access_token;localStorage.setItem("ql_token",token);$("loginError").textContent="";await start()}catch(e){$("loginError").textContent=e.message}};
$("logout").onclick=logout;
document.querySelectorAll("nav button").forEach(b=>b.onclick=()=>{document.querySelectorAll("nav button").forEach(x=>x.classList.remove("active"));b.classList.add("active");document.querySelectorAll(".page").forEach(p=>p.hidden=true);$(b.dataset.page).hidden=false});
async function refreshAll(){await Promise.all([loadDashboard(),loadSoldiers(),loadTrainings(),loadScores()]);await loadAttendance()}
async function loadDashboard(){let d=await api("/dashboard");$("total").textContent=d.total_soldiers;$("active").textContent=d.active_soldiers;$("today").textContent=d.today_attendance;$("trainingCount").textContent=d.training_count}
async function loadSoldiers(q=""){soldiers=await api("/soldiers?q="+encodeURIComponent(q));$("soldierRows").innerHTML=soldiers.map(s=>`<tr><td>${esc(s.code)}</td><td>${esc(s.full_name)}</td><td>${esc(s.unit||"")}</td><td>${esc(s.position||"")}</td><td>${esc(s.rank||"")}</td><td>${esc(s.status)}</td><td><button class="secondary" onclick="editSoldier(${s.id})">Sửa</button></td></tr>`).join("")}
$("searchSoldier").onclick=()=>loadSoldiers($("soldierSearch").value);
$("addSoldier").onclick=()=>soldierForm();
window.editSoldier=id=>{let s=soldiers.find(x=>x.id===id);soldierForm(s)};
function soldierForm(s={}){modal("Thông tin quân nhân",[
["code","Mã quân nhân",s.code||""],["full_name","Họ và tên",s.full_name||""],["unit","Đơn vị",s.unit||""],["position","Chức vụ",s.position||""],["rank","Cấp bậc",s.rank||""],["status","Trạng thái",s.status||"Đang công tác","select",["Đang công tác","Nghỉ phép","Công tác","Đi viện","Khác"]],["note","Ghi chú",s.note||"","textarea"]
],async v=>{await api("/soldiers"+(s.id?"/"+s.id:""),{method:s.id?"PUT":"POST",body:JSON.stringify(v)});await loadSoldiers();await loadDashboard();toast("Đã lưu quân nhân")})}
async function loadAttendance(){let rows=await api("/attendance?day="+$("attDate").value);let map=new Map(rows.map(x=>[x.soldier_id,x]));$("attendanceRows").innerHTML=soldiers.map(s=>{let a=map.get(s.id);return `<tr><td>${esc(s.code)}</td><td>${esc(s.full_name)}</td><td>${esc(s.unit)}</td><td><select id="state${s.id}">${["Có mặt","Nghỉ phép","Công tác","Đi viện","Vắng không phép","Khác"].map(x=>`<option ${a?.state===x?"selected":""}>${x}</option>`).join("")}</select></td><td><input id="note${s.id}" value="${esc(a?.note||"")}"></td><td><button onclick="saveAttendance(${s.id})">Lưu</button></td></tr>`}).join("")}
$("loadAttendance").onclick=loadAttendance;
window.saveAttendance=async id=>{await api("/attendance",{method:"POST",body:JSON.stringify({soldier_id:id,work_date:$("attDate").value,state:$("state"+id).value,note:$("note"+id).value})});toast("Đã lưu điểm danh");await loadDashboard()};
async function loadTrainings(){trainings=await api("/training");$("trainingList").innerHTML=trainings.map(t=>`<article class="training-card"><h3>${esc(t.title)}</h3><p>${esc(t.subject||"")}</p><p>${t.training_date} · ${esc(t.unit||"")}</p><p>${esc(t.note||"")}</p></article>`).join("")||"<p>Chưa có nội dung huấn luyện.</p>"}
$("addTraining").onclick=()=>modal("Thêm nội dung huấn luyện",[["title","Tên nội dung",""],["subject","Môn huấn luyện",""],["training_date","Ngày huấn luyện",today,"date"],["unit","Đơn vị áp dụng",""],["note","Ghi chú","","textarea"]],async v=>{await api("/training",{method:"POST",body:JSON.stringify(v)});await loadTrainings();await loadDashboard();toast("Đã thêm nội dung")});
async function loadScores(){let rows=await api("/scores");$("scoreRows").innerHTML=rows.map(s=>`<tr><td>${esc(s.code)}</td><td>${esc(s.full_name)}</td><td>${esc(s.training_title)}</td><td>${s.score}</td><td>${esc(s.classification||"")}</td><td>${esc(s.note||"")}</td></tr>`).join("")}
$("addScore").onclick=()=>{if(!soldiers.length||!trainings.length)return toast("Cần có quân nhân và nội dung huấn luyện trước");modal("Nhập kết quả huấn luyện",[["soldier_id","Quân nhân","select",soldiers.map(s=>[s.id,s.code+" - "+s.full_name])],["training_id","Nội dung","select",trainings.map(t=>[t.id,t.title])],["score","Điểm (0–10)","0","number"],["classification","Xếp loại",""],["note","Ghi chú","","textarea"]],async v=>{v.soldier_id=+v.soldier_id;v.training_id=+v.training_id;v.score=+v.score;await api("/scores",{method:"POST",body:JSON.stringify(v)});await loadScores();toast("Đã lưu kết quả")})};
function modal(title,fields,save){$("modalTitle").textContent=title;$("modalFields").innerHTML=fields.map(f=>{let [id,label,val,type,opts]=f;if(type==="select"){let options=Array.isArray(val)?val.map(([v,l])=>`<option value="${v}">${esc(l)}</option>`).join(""):opts.map(x=>`<option ${x===val?"selected":""}>${esc(x)}</option>`).join("");return `<label>${label}<select name="${id}">${options}</select></label>`}return `<label>${label}${type==="textarea"?`<textarea name="${id}">${esc(val)}</textarea>`:`<input name="${id}" type="${type||"text"}" value="${esc(val)}" ${id==="score"?'min="0" max="10" step="0.1"':""} required>`}</label>`}).join("");$("modal").showModal();$("modalForm").onsubmit=async e=>{e.preventDefault();let v=Object.fromEntries(new FormData(e.target));try{await save(v);$("modal").close()}catch(err){toast(err.message)}}}
$("cancelModal").onclick=()=>$("modal").close();
function esc(x){return String(x??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]))}
function download(path){fetch("/api"+path,{headers:{Authorization:"Bearer "+token}}).then(r=>{if(!r.ok)throw Error("Không thể xuất file");return r.blob()}).then(b=>{let a=document.createElement("a");a.href=URL.createObjectURL(b);a.download=path.split("/").pop();a.click();URL.revokeObjectURL(a.href)}).catch(e=>toast(e.message))}
$("exportSoldiers").onclick=()=>download("/export/soldiers.csv");$("exportScores").onclick=()=>download("/export/scores.csv");
start();

$("reportStart").value=new Date(new Date().getFullYear(),new Date().getMonth(),1).toISOString().slice(0,10);
$("reportEnd").value=today;
$("runPersonnelReport").onclick=async()=>{
 try{
  let d=await api(`/reports/personnel?start=${$("reportStart").value}&end=${$("reportEnd").value}`);
  $("personnelReport").innerHTML=`<p><b>${d.attendance_records}</b> lượt ghi nhận từ ${d.start} đến ${d.end}</p><div class="table-wrap"><table><thead><tr><th>Đơn vị</th><th>Có mặt</th><th>Nghỉ phép</th><th>Công tác</th><th>Đi viện</th><th>Vắng không phép</th><th>Khác</th></tr></thead><tbody>${d.by_unit.map(x=>`<tr><td>${esc(x.unit)}</td>${["Có mặt","Nghỉ phép","Công tác","Đi viện","Vắng không phép","Khác"].map(k=>`<td>${x[k]||0}</td>`).join("")}</tr>`).join("")}</tbody></table></div>`;
 }catch(e){toast(e.message)}
};
$("runTrainingReport").onclick=async()=>{
 try{
  let d=await api("/reports/training");
  let subj=`<h4>Thống kê theo nội dung</h4><div class="table-wrap"><table><thead><tr><th>Nội dung</th><th>Số lượt</th><th>Điểm TB</th><th>Giỏi</th><th>Khá</th><th>Đạt</th><th>Chưa đạt</th></tr></thead><tbody>${d.subjects.map(x=>`<tr><td>${esc(x.training)}</td><td>${x.count}</td><td>${x.average}</td><td>${x.excellent}</td><td>${x.good}</td><td>${x.pass}</td><td>${x.below}</td></tr>`).join("")}</tbody></table></div>`;
  let indiv=`<h4>Kết quả từng quân nhân</h4><div class="table-wrap"><table><thead><tr><th>Mã</th><th>Họ tên</th><th>Đơn vị</th><th>Số nội dung</th><th>Điểm TB</th><th>Xếp loại</th></tr></thead><tbody>${d.individuals.map(x=>`<tr><td>${esc(x.code)}</td><td>${esc(x.full_name)}</td><td>${esc(x.unit)}</td><td>${x.count}</td><td>${x.average}</td><td>${esc(x.classification)}</td></tr>`).join("")}</tbody></table></div>`;
  $("trainingReport").innerHTML=subj+indiv;
 }catch(e){toast(e.message)}
};
$("exportPersonnelReport").onclick=()=>download(`/reports/personnel.csv?start=${$("reportStart").value}&end=${$("reportEnd").value}`);
$("exportTrainingReport").onclick=()=>download("/reports/training.csv");
