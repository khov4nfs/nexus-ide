'use strict';
// Reviewed preload for the pinned TypeScript LSP only. Upstream overrides
// execArgv when forking tsserver. Preserve interpreter constraints explicitly.
const childProcess=require('node:child_process');
const {syncBuiltinESMExports}=require('node:module');
const path=require('node:path');
const fs=require('node:fs');
const flags=Object.freeze(['--no-opt','--no-sparkplug','--no-maglev','--no-lazy','--liftoff-only','--single-threaded','--v8-pool-size=1']);
function checkedFork(original,entry,nodeExecutable){
    return function(modulePath,args,options){
        if(typeof modulePath!=='string'||path.resolve(modulePath)!==entry||fs.realpathSync(modulePath)!==entry)throw Error('Unreviewed TypeScript child entry');
        const supplied=options?.execArgv??[];
        if(!Array.isArray(supplied)||supplied.some(a=>!/^--max-old-space-size=[0-9]+$/.test(a)))throw Error('Unreviewed TypeScript child flags');
        return original.call(this,modulePath,args,{...options,execPath:nodeExecutable,execArgv:[...flags,...supplied]});
    };
}
function install(){
    const entry=process.env.NEXUS_TS_CHILD_ENTRY,nodeExecutable=process.env.NEXUS_TS_CHILD_NODE;
    if(!entry||!nodeExecutable||!path.isAbsolute(entry)||!path.isAbsolute(nodeExecutable)||!flags.every(f=>process.execArgv.includes(f)))throw Error('Missing reviewed TypeScript launcher configuration');
    childProcess.fork=checkedFork(childProcess.fork,entry,nodeExecutable);
    syncBuiltinESMExports();
}
module.exports={flags,checkedFork};
// --require executes this before the ESM language server loads.
if(process.env.NEXUS_TS_CHILD_ENTRY)install();
