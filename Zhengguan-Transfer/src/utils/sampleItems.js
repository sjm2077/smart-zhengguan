import {shanghaiDate} from './employmentHub.js'
const cases=[
  ['开题报告复核','培养','6 份报告已收齐，2 份研究方法说明待补充','/training','核对选题与研究方法','对照开题要求复核材料','汇总补交材料并登记回执'],
  ['中期组会准备','培养','8 份进展记录中有 3 份待确认下一阶段安排','/training','整理组会讨论问题','核对中期考核批次','登记会议时间与场地'],
  ['答辩前论文修订','学位','4 份修订稿中有 1 份待核对修改说明','/degree-defense','逐项核对评阅意见','核对送审版本与归档版本','收集签字版修改说明'],
  ['课程成绩复核','课程','3 门课程共 12 条成绩变更申请待复核','/training-course','核实课程修读情况','对照成绩单复核变更依据','整理变更申请与审批回执'],
  ['学分认定材料核查','课程','9 份跨院选课申请中有 2 份缺课程大纲','/training-course','核实课程与研究方向的关联','对照培养方案核查学分认定条件','收集缺失的课程大纲'],
  ['学位申请批次核对','学位','18 份申请中有 3 份材料版本待确认','/degree','确认论文定稿版本','核对申请批次与送审版本','登记材料清单及接收时间'],
  ['奖助材料补交','奖助','24 份申请中有 5 份待补充佐证材料','/scholarship','复核科研成果佐证','核查申请人学籍范围','整理缺项与补交通知草稿'],
  ['学籍异动交接','学籍','本周 7 份申请，2 份待接收归档回执','/academic-change','确认培养安排变动','核对异动生效日期','登记经办岗位及归档回执'],
  ['答辩会务安排','学位','3 场答辩共 15 人次，1 场尚未确认场地','/degree-defense','确认答辩时段','核对答辩分组与场次','确认场地和设备并整理会务单']
]
export function sampleItems(role,now=new Date()){
  const today=shanghaiDate(now)
  return cases.slice(role*3,role*3+3).map(([title,area,summary,path,...actions],i)=>{
    const day=new Date(today+'T00:00:00Z')
    day.setUTCDate(day.getUTCDate()+[0,1,3][i])
    return {key:'sample/'+(role*3+i),title:'模拟 · '+title,area,source:'模拟事项 · '+area,
      lines:[summary],actions,note:'仅供流程演练，数字不计入业务统计。',to:{path},due:day.toISOString().slice(0,10)}
  })
}
