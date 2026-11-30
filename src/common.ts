import {callable} from "@decky/api";
export type Stage={status:string;percent?:number;missing:number;changed:number;config:number;unknown:number;stale:number;verified:number;files:number;integrity:string;tested?:boolean;details?:string[]};
export type Status={ready:boolean;busy:boolean;error?:string;version?:string;game?:string;free?:number;stages:Record<string,Stage>;profiles:{id:string;label:string}[];save?:boolean;dependencies?:Record<string,string>;snapshot?:boolean;windows_repair?:{version:string;overrides:number;time:number};protontricks?:boolean;job?:{action?:string;running?:boolean;ok?:boolean;message?:string;estimate?:number};log?:string};
export const getStatus=callable<[string],Status>("get_status");
export const startAction=callable<[string,string],{ok:boolean;message:string}>("start_action");
export const title="Decky Mod Manager";
export const colors={green:"#88d4b2",yellow:"#edc777",red:"#f39492",muted:"#9da9b8",surface:"#1e2938"};

