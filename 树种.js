// 树种：想加新树，抄一行改名字、颜色和形状，存好刷新网页就有。
// acc 按钮色 b1 b2 背景上下色 ink 字色 bark 树皮 dark mid lite 叶子的暗中亮 pot 花盆
// shape 叶形：flower 花瓣、fan 扇形、maple 枫叶、needle 松针、willow 垂柳条；size 叶子大小 n 每团叶子数 pad 叶团宽高
// bloom 做完一件开的那簇花叶是什么颜色，要和这棵树同一路、又比叶子跳一点；不写会按叶形自动配
// spread 树冠多宽 lean 树干多弯 rise 多高 fall 1=会飘落 snow 1=下雪 lamp 1=浇一滴亮一盏灯笼 fire 1=放烟花 sign 花盆上的字（前面自动加年份） on 深色背景上的字色
const SPECIES={
 樱花:{acc:'#d9698c',b1:'#fff3f3',b2:'#f4cdd6',ink:'#4a2c37',bark:['#4b3036','#7d5757'],dark:'#d4668c',mid:'#f3a3bb',lite:'#fff0f3',pot:'#5e7f8c',shape:'flower',size:.082,n:210,pad:[.50,.33],spread:1,lean:.32,rise:1,fall:1},
 银杏:{acc:'#c98a12',b1:'#fff8e6',b2:'#f0dcae',ink:'#443216',bark:['#54402c','#8a6d4c'],dark:'#c37a0c',mid:'#f0b429',lite:'#ffe998',pot:'#37536b',shape:'fan',size:.088,n:200,pad:[.42,.36],spread:.78,lean:.12,rise:1.04,fall:1},
 红枫:{acc:'#bf3a24',b1:'#fbf1e8',b2:'#ebcdb8',ink:'#43241c',bark:['#3d2b28','#705049'],dark:'#8e1b1b',mid:'#d9412a',lite:'#ff9a55',pot:'#c9bfae',shape:'maple',size:.098,n:190,pad:[.54,.20],spread:.96,lean:.36,rise:.98,fall:1},
 青松:{acc:'#3f7a5a',b1:'#f2f5ec',b2:'#cfdccb',ink:'#22352b',bark:['#4a3328','#8b5f45'],dark:'#1c4a3a',mid:'#3f7f56',lite:'#a9cf83',pot:'#a4553a',shape:'needle',size:.12,n:260,pad:[.48,.15],spread:.92,lean:.5,rise:.96,fall:0},
 雪梅:{acc:'#c23a55',b1:'#2b3a5c',b2:'#8b9cc0',ink:'#26304a',bark:['#2c2529','#5b4a4c'],dark:'#8f1d3c',mid:'#dd4a68',lite:'#ffd9df',on:'#f3f5ff',pot:'#e9e6df',shape:'flower',size:.07,n:105,pad:[.46,.26],spread:.98,lean:.46,rise:1.02,fall:1,snow:1},
 蓝花楹:{acc:'#6f5cc2',b1:'#f2eefa',b2:'#d9cdf0',ink:'#3a2f5a',bark:['#4b433c','#87745e'],dark:'#5b4bb8',mid:'#8d78e0',lite:'#e8defc',pot:'#b3835e',shape:'flower',size:.07,n:210,pad:[.50,.33],spread:1,lean:.3,rise:1,fall:1},
 元旦:{acc:'#c4302b',b1:'#121a40',b2:'#5b3768',ink:'#3a1e22',on:'#fff4e0',bark:['#3c2622','#6e4a3c'],dark:'#b06a14',mid:'#eeb032',lite:'#ffeca8',pot:'#a9231f',shape:'flower',size:.064,n:150,pad:[.48,.30],spread:1.06,lean:.24,rise:1,fall:1,lamp:1,fire:1,sign:'新年快乐'}
};
