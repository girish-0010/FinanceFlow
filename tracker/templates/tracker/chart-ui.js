if (window.Chart) {
  const data = JSON.parse(document.getElementById('report-data').textContent);
  const reduced = matchMedia('(prefers-reduced-motion: reduce)').matches;
  const palette = ['#a99aff','#7feac3','#ffc182','#f495bc','#84bbff','#d0e686'];
  const format = n => '₹'+Number(n).toLocaleString('en-IN',{maximumFractionDigits:2});
  const shared = {maintainAspectRatio:false,animation:reduced?false:{duration:360}};
  const css=key=>getComputedStyle(document.documentElement).getPropertyValue(key).trim();
  const grid=css('--line');
  Chart.defaults.color=css('--muted');
  const trend = document.getElementById('trend');
  if (trend) new Chart(trend, {
    type:'bar',
    data:{labels:data.trend.labels,datasets:[
      {label:'Income',data:data.trend.income.map(Number),backgroundColor:css('--chart-income'),borderRadius:5,maxBarThickness:25},
      {label:'Expenses',data:data.trend.expenses.map(Number),backgroundColor:css('--chart-expense'),borderRadius:5,maxBarThickness:25}
    ]},
    options:{...shared,interaction:{mode:'index',intersect:false},
      scales:{x:{grid:{display:false},ticks:{maxRotation:0,autoSkip:true,maxTicksLimit:7}},
      y:{beginAtZero:true,grid:{color:grid},ticks:{maxTicksLimit:5,callback:value=>format(value)}}},
      plugins:{legend:{position:'bottom',align:'start',labels:{usePointStyle:true,pointStyle:'rectRounded',boxWidth:8,padding:18}},
      tooltip:{callbacks:{label:ctx=>ctx.dataset.label+': '+format(ctx.parsed.y)}}}}
  });
  const categories = document.getElementById('categories-chart');
  if (categories) new Chart(categories, {
    type:'doughnut', data:{labels:data.categories.map(x=>x.label),datasets:[{
      data:data.categories.map(x=>Number(x.value)),backgroundColor:data.categories.map((_,i)=>palette[i%palette.length]),
      borderWidth:3,borderColor:css('--panel'),hoverOffset:8,borderRadius:5
    }]},
    plugins:[{id:'centerBalance',afterDraw(chart){
      const point=chart.getDatasetMeta(0).data[0]; if(!point)return;
      const total=chart.data.datasets[0].data.reduce((a,b)=>a+Number(b),0);
      const ctx=chart.ctx;ctx.save();ctx.textAlign='center';ctx.textBaseline='middle';
      ctx.fillStyle=css('--muted');ctx.font='600 11px system-ui';ctx.fillText('TOTAL SPENT',point.x,point.y-10);
      ctx.fillStyle=css('--text');ctx.font='750 16px system-ui';ctx.fillText(format(total),point.x,point.y+10,point.innerRadius*1.75);ctx.restore();
    }}],
    options:{...shared,cutout:'75%',layout:{padding:8},
      plugins:{legend:{display:false},tooltip:{callbacks:{label:ctx=>ctx.label+': '+format(ctx.parsed)}}},
      onHover:(e,items)=>{if(e.native?.target)e.native.target.style.cursor=items.length?'pointer':'';},
      onClick:(_,segments)=>{
        if (!segments.length) return;
        const url=new URL(location.href);url.searchParams.set('category',data.categories[segments[0].index].key);
        url.searchParams.delete('search');url.hash='transactions';location.assign(url);
      }}
  });
  window.addEventListener('financeflow-theme',()=>{
    const cash=Chart.getChart('trend'),mix=Chart.getChart('categories-chart');
    Chart.defaults.color=css('--muted');
    if(cash){
      cash.data.datasets[0].backgroundColor=css('--chart-income');
      cash.data.datasets[1].backgroundColor=css('--chart-expense');
      cash.options.scales.x.ticks.color=css('--muted');
      cash.options.scales.y.ticks.color=css('--muted');
      cash.options.scales.y.grid.color=css('--line');
      cash.options.plugins.legend.labels.color=css('--muted');
      cash.update('none');
    }
    if(mix){mix.data.datasets[0].borderColor=css('--panel');mix.update('none');}
  });
}
