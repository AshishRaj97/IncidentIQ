export type Job = {
  id:string; filename:string; status:string; stage:string; progress:number; message:string;
  dashboard_ready:boolean; report_ready:boolean; dataset_id?:string; warning?:string; error?:string
}
export type Widget = {
  id:string; type:'metric'|'donut'|'bar'|'table'; title:string; value?:number|string;
  suffix?:string; note?:string; data?:Array<{name:string;value:number;[key:string]:any}>;
  columns?:string[]
}
export type DashboardData = {
  dataset:{total_records:number;time_range:any;services:Record<string,number>;environments:string[];regions:string[]};
  widgets:Widget[]; generated_at:string; limitations:string[]
}
