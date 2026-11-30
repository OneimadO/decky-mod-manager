import pkg from "../package.json";
export const VERSION=pkg.version;
import {callable} from "@decky/api";
export type Stage={status:string;percent?:number;missing:number;changed:number;config:number;unknown:number;stale:number;verified:number;files:number;integrity:string;tested?:boolean;details?:string[];disk_bytes?:number;logical_bytes?:number;owned_bytes?:number};
export type Status={ready:boolean;busy:boolean;error?:string;version?:string;game?:string;free?:number;game_free?:number;storage?:GameStorage;stages:Record<string,Stage>;profiles:{id:string;label:string}[];save?:boolean;dependencies?:Record<string,string>;snapshot?:boolean;windows_repair?:{version:string;overrides:number;time:number};protontricks?:boolean;job?:{action?:string;running?:boolean;ok?:boolean;message?:string;estimate?:number};log?:string};
export const getStatus=callable<[string],Status>("get_status");
export const startAction=callable<[string,string],{ok:boolean;message:string}>("start_action");
export const title="Decky Mod Manager";
export const colors={green:"#88d4b2",yellow:"#edc777",red:"#f39492",muted:"#9da9b8",surface:"#1e2938"};


export type Measure={bytes:number;logical?:number;complete:boolean;free?:number;error?:string};
export type ModStorage={download_bytes:number;archive_bytes:number;archives_complete:boolean};
export type GameStorage={mods:Record<string,ModStorage>;downloads:Measure;archives:Measure;auto_clean_downloads:boolean};
export function formatBytes(n:number){return n>=1024**3?(n/1024**3).toFixed(2)+" Gio":n>=1024**2?(n/1024**2).toFixed(1)+" Mio":n>=1024?(n/1024).toFixed(0)+" Kio":n+" o";}
