// 后端把学员的工作台网页递出去时，会在最前面加上这一段：
// 网页照旧以为自己存在浏览器里，其实每次存都抄一份进数据库；别处改了，这里自动刷新。
(function(){
  var H={'X-Key':window.__k,'Content-Type':'application/json'},known={},wait={},busy=false,files='';
  var P=Storage.prototype,set=P.setItem,del=P.removeItem,bad=null;
  function say(t){if(!bad){bad=document.createElement('div');bad.style.cssText='position:fixed;z-index:99999;left:50%;top:14px;transform:translateX(-50%);background:#b3261e;color:#fff;padding:12px 20px;border-radius:12px;font:16px/1.4 sans-serif;box-shadow:0 4px 18px #0005'}bad.textContent=t;if(t)document.body&&document.body.appendChild(bad);else bad.remove()}
  var x=new XMLHttpRequest();x.open('GET','/api/book',false);x.setRequestHeader('X-Key',window.__k);
  try{x.send();var b=JSON.parse(x.responseText);files=b.files;
    b.names.forEach(function(n){if(!(n in b.book))del.call(localStorage,n)});
    for(var n in b.book){set.call(localStorage,n,b.book[n][0]);known[n]=b.book[n][1]}
  }catch(e){document.addEventListener('DOMContentLoaded',function(){say('连不上后端，先别改任务')})}
  function push(){var n=Object.keys(wait)[0];if(busy||n===undefined)return;var v=wait[n];delete wait[n];busy=true;
    fetch('/api/book',{method:'POST',headers:H,keepalive:JSON.stringify(v||'').length<60000,body:JSON.stringify({name:n,value:v,base:known[n]||0})}).then(function(r){
      if(r.status===409){location.reload();return}
      if(!r.ok)throw 0;return r.json().then(function(j){known[n]=j.ver;busy=false;say('');push()})
    }).catch(function(){busy=false;if(!(n in wait))wait[n]=v;say('没存上，连不上后端。看看电脑上的黑窗口关了没有')})}
  P.setItem=function(n,v){set.call(this,n,v);if(this===localStorage){wait[n]=String(v);push()}};
  P.removeItem=function(n){del.call(this,n);if(this===localStorage){wait[n]=null;push()}};
  setInterval(function(){if(busy)return;if(Object.keys(wait).length)return push();
    fetch('/api/book?v=1',{headers:H}).then(function(r){return r.json()}).then(function(b){
      if(busy||Object.keys(wait).length)return;say('');
      var same=b.files===files;for(var n in b.vers)if(b.vers[n]!==(known[n]||0))same=false;
      var a=document.activeElement;if(!same&&!(a&&/INPUT|TEXTAREA/.test(a.tagName)&&a.value&&a.type!=='date'&&a.type!=='checkbox'))location.reload()
    }).catch(function(){say('连不上后端，先别改任务')})},900);
})();
