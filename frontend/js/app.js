const charts = {};
async function api(path, options = {}) {
  const response = await fetch(path, options);
  if (!response.ok) throw new Error((await response.json()).detail || `Request failed: ${response.status}`);
  return response.json();
}
function toast(message) {
  const node = document.getElementById("toast");
  node.textContent = message;
  node.classList.add("show");
  setTimeout(() => node.classList.remove("show"), 2600);
}
function table(headers, rows) {
  return `<table><thead><tr>${headers.map(h => `<th>${h}</th>`).join("")}</tr></thead><tbody>${rows.join("")}</tbody></table>`;
}
function drawChart(id, type, data) {
  if (!window.Chart) return;
  if (charts[id]) charts[id].destroy();
  charts[id] = new Chart(document.getElementById(id), {type, data, options:{responsive:true,maintainAspectRatio:false,plugins:{legend:{position:"bottom"}},scales:type==="line"||type==="bar"?{y:{beginAtZero:true}}:{}}});
}
async function loadDashboard() {
  const data = await api("/api/dashboard");
  document.getElementById("totalNodes").textContent=data.total_nodes;
  document.getElementById("onlineNodes").textContent=data.online_nodes;
  document.getElementById("activePurifiers").textContent=data.active_purifiers;
  document.getElementById("nodeHealth").textContent=`${data.offline_nodes} offline`;
  document.getElementById("highestPm").textContent=data.highest_location?`${data.highest_location.pm25.toFixed(1)} ug/m3`:"-";
  document.getElementById("highestLocation").textContent=data.highest_location?.location||"-";
  document.getElementById("modeBadge").textContent=data.simulation_mode?"Simulation mode":"Hardware mode";
  document.getElementById("latestTable").innerHTML=table(["Location","PM2.5","PM10","Temperature","Humidity"],data.latest_readings.map(r=>`<tr><td>${r.location}</td><td>${r.pm25.toFixed(1)}</td><td>${r.pm10.toFixed(1)}</td><td>${r.temperature.toFixed(1)} C</td><td>${r.humidity.toFixed(1)}%</td></tr>`));
  document.getElementById("alertList").innerHTML=data.alerts.length?data.alerts.map(a=>`<div class="alert-item ${a.severity}"><strong>${a.category.replaceAll("_"," ")}</strong><small>${a.message}</small></div>`).join(""):'<div class="alert-item"><strong>No active alerts</strong><small>No unacknowledged alerts</small></div>';
  const readings=await api("/api/readings?hours=24&limit=100");
  const ordered=readings.slice().reverse();
  drawChart("trendChart","line",{labels:ordered.map(r=>new Date(r.recorded_at).toLocaleTimeString([],{hour:"2-digit",minute:"2-digit"})),datasets:[{label:"PM2.5",data:ordered.map(r=>r.pm25),borderColor:"#1769aa",backgroundColor:"rgba(23,105,170,.08)",fill:true,tension:.35}]});
  drawChart("locationChart","bar",{labels:data.latest_readings.map(r=>r.location.replace("Delhi - ","").replace("Noida - ","")),datasets:[{label:"PM2.5 ug/m3",data:data.latest_readings.map(r=>r.pm25),backgroundColor:["#1769aa","#16a6a1","#d68a20"]}]});
}

async function restoreSession() {
  const token = localStorage.getItem("airguard_token");
  if (!token) return;
  try {
    const response = await fetch("/api/auth/me", {headers: {"Authorization": `Bearer ${token}`}});
    if (!response.ok) throw new Error("expired");
    const user = await response.json();
    document.getElementById("authArea").innerHTML =
      `<span class="status online">${user.name}</span> <button id="logoutButton" class="button">Sign out</button>`;
    document.getElementById("logoutButton").addEventListener("click", () => {
      localStorage.removeItem("airguard_token");
      location.reload();
    });
  } catch (error) {
    localStorage.removeItem("airguard_token");
  }
}

async function tickSimulation() {
  try {
    const dashboard = await api("/api/dashboard");
    if (!dashboard.simulation_mode) return;
    await api("/api/simulation/tick", {method: "POST"});
  } catch (error) {
    // Keep the dashboard readable if the live refresh is temporarily unavailable.
  }
}
async function loadMonitoring(){
  const readings=await api("/api/readings?hours=168&limit=100");
  document.getElementById("readingsTable").innerHTML=table(["Node","PM2.5","PM10","Temperature","Humidity","Source","Recorded"],readings.map(r=>`<tr><td>${r.device_id}</td><td>${r.pm25.toFixed(1)}</td><td>${r.pm10.toFixed(1)}</td><td>${r.temperature.toFixed(1)} C</td><td>${r.humidity.toFixed(1)}%</td><td>${r.source}</td><td>${new Date(r.recorded_at).toLocaleString()}</td></tr>`));
}
async function loadDevices(){
  const[devices,purifiers]=await Promise.all([api("/api/devices"),api("/api/purifiers")]);
  document.getElementById("deviceTable").innerHTML=table(["Device","Location","Serial","Status","Purifier","Purifier state","Action"],devices.map(d=>{
    const unit=purifiers.find(p=>p.device_id===d.id);
    const action=unit?`<button class="button small ${unit.status==="on"?"danger":""}" data-control="${unit.id}" data-action="${unit.status==="on"?"off":"on"}">${unit.status==="on"?"Turn off":"Turn on"}</button>`:"-";
    return `<tr><td>${d.name}</td><td>${d.location}</td><td>${d.serial_number}</td><td><span class="status ${d.status}">${d.status}</span></td><td>${unit?.name||"-"}</td><td><span class="status ${unit?.status||"off"}">${unit?.status||"off"}</span></td><td>${action}</td></tr>`;
  }));
}
async function loadAnalytics(){
  const rows=await api("/api/analytics?hours=168");
  drawChart("analyticsChart","bar",{labels:rows.map(r=>r.location),datasets:[{label:"Average PM2.5",data:rows.map(r=>r.average_pm25),backgroundColor:"#1769aa"},{label:"Average PM10",data:rows.map(r=>r.average_pm10),backgroundColor:"#16a6a1"}]});
}
async function loadAlerts(){
  const alerts=await api("/api/alerts?limit=100");
  document.getElementById("allAlerts").innerHTML=alerts.length?alerts.map(a=>`<div class="alert-item ${a.severity}"><strong>${a.category.replaceAll("_"," ")} - ${a.severity}</strong><small>${a.message}</small></div>`).join(""):'<div class="alert-item"><strong>No alerts</strong><small>No recorded alerts</small></div>';
}
async function loadThresholds(){
  const threshold=await api("/api/thresholds");
  const form=document.getElementById("thresholdForm");
  Object.entries(threshold).forEach(([key,value])=>{if(form.elements[key])form.elements[key].value=value});
}
async function controlPurifier(unitId,action){
  try{
    const token=localStorage.getItem("airguard_token");
    if(!token){toast("Sign in as an admin or operator");return}
    await api(`/api/purifiers/${unitId}/control`,{method:"POST",headers:{"Content-Type":"application/json","Authorization":`Bearer ${token}`},body:JSON.stringify({action,reason:"Operator dashboard request"})});
    toast(`Purifier ${action==="on"?"activated":"deactivated"} in simulation mode`);
    await loadDevices();
  }catch(error){toast(error.message)}
}
document.querySelectorAll(".nav-link").forEach(link=>link.addEventListener("click",event=>{
  event.preventDefault();
  document.querySelectorAll(".nav-link").forEach(item=>item.classList.remove("active"));link.classList.add("active");
  document.querySelectorAll(".view").forEach(view=>view.classList.remove("active"));document.getElementById(link.dataset.view).classList.add("active");
  document.getElementById("pageTitle").textContent=link.textContent;document.querySelector(".sidebar").classList.remove("open");
  if(link.dataset.view==="monitoring")loadMonitoring();if(link.dataset.view==="devices")loadDevices();if(link.dataset.view==="analytics")loadAnalytics();if(link.dataset.view==="alerts")loadAlerts();if(link.dataset.view==="settings")loadThresholds();
}));
document.getElementById("menuButton").addEventListener("click",()=>document.querySelector(".sidebar").classList.toggle("open"));
document.getElementById("refreshDevices").addEventListener("click",loadDevices);
const loginButton = document.getElementById("loginButton");
if (loginButton) loginButton.addEventListener("click",()=>document.getElementById("loginDialog").classList.add("open"));
document.getElementById("cancelLogin").addEventListener("click",()=>document.getElementById("loginDialog").classList.remove("open"));
document.getElementById("loginForm").addEventListener("submit",async event=>{
  event.preventDefault();
  const form=event.target;
  try{
    const data=await api("/api/auth/login",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({email:form.elements.email.value,password:form.elements.password.value})});
    localStorage.setItem("airguard_token",data.access_token);
    document.getElementById("loginDialog").classList.remove("open");
    document.getElementById("authArea").innerHTML=`<span class="status online">${data.user.name}</span> <button id="logoutButton" class="button">Sign out</button>`;
    document.getElementById("logoutButton").addEventListener("click",()=>{localStorage.removeItem("airguard_token");location.reload()});
    toast("Signed in");
  }catch(error){toast(error.message)}
});
document.getElementById("deviceForm").addEventListener("submit",async event=>{
  event.preventDefault();
  const form=event.target;
  const token=localStorage.getItem("airguard_token");
  if(!token){toast("Sign in as an admin or operator");return}
  const payload={name:form.elements.name.value,location:form.elements.location.value,serial_number:form.elements.serial_number.value};
  try{
    await api("/api/devices",{method:"POST",headers:{"Content-Type":"application/json","Authorization":`Bearer ${token}`},body:JSON.stringify(payload)});
    form.reset();toast("Monitoring node added");await loadDevices();
  }catch(error){toast(error.message)}
});
document.getElementById("deviceTable").addEventListener("click",event=>{const button=event.target.closest("[data-control]");if(button)controlPurifier(button.dataset.control,button.dataset.action)});
document.getElementById("runAgentButton").addEventListener("click",async()=>{try{const result=await api("/api/agents/run",{method:"POST"});toast(`AI workflow completed: ${result.report.recommendation}`)}catch(error){toast(error.message)}});
document.getElementById("assistantForm").addEventListener("submit",async event=>{
  event.preventDefault();const input=document.getElementById("assistantInput");const history=document.getElementById("chatHistory");const question=input.value.trim();if(!question)return;
  history.insertAdjacentHTML("beforeend",`<div class="user-message">${question.replace(/[<>&]/g,c=>({"<":"&lt;",">":"&gt;","&":"&amp;"})[c])}</div>`);input.value="";
  try{const data=await api("/api/assistant/query",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({question})});history.insertAdjacentHTML("beforeend",`<div class="assistant-message">${data.answer}</div>`)}catch(error){history.insertAdjacentHTML("beforeend",`<div class="assistant-message">${error.message}</div>`)}
  history.scrollTop=history.scrollHeight;
});
document.getElementById("thresholdForm").addEventListener("submit",async event=>{
  event.preventDefault();
  const form=event.target;
  const payload={};
  [...form.elements].forEach(el=>{if(el.name)payload[el.name]=Number(el.value)});
  try{
    const token=localStorage.getItem("airguard_token");
    if(!token){toast("Sign in as an administrator");return}
    await api("/api/thresholds",{method:"PUT",headers:{"Content-Type":"application/json","Authorization":`Bearer ${token}`},body:JSON.stringify(payload)});
    toast("Thresholds saved");
  }catch(error){toast(error.message)}
});
restoreSession();
loadDashboard().catch(error=>toast(error.message));
setInterval(async () => {
  await tickSimulation();
  await loadDashboard().catch(() => {});
}, 15000);
