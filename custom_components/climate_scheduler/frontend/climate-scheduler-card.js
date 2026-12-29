/******************************************************************************
Copyright (c) Microsoft Corporation.

Permission to use, copy, modify, and/or distribute this software for any
purpose with or without fee is hereby granted.

THE SOFTWARE IS PROVIDED "AS IS" AND THE AUTHOR DISCLAIMS ALL WARRANTIES WITH
REGARD TO THIS SOFTWARE INCLUDING ALL IMPLIED WARRANTIES OF MERCHANTABILITY
AND FITNESS. IN NO EVENT SHALL THE AUTHOR BE LIABLE FOR ANY SPECIAL, DIRECT,
INDIRECT, OR CONSEQUENTIAL DAMAGES OR ANY DAMAGES WHATSOEVER RESULTING FROM
LOSS OF USE, DATA OR PROFITS, WHETHER IN AN ACTION OF CONTRACT, NEGLIGENCE OR
OTHER TORTIOUS ACTION, ARISING OUT OF OR IN CONNECTION WITH THE USE OR
PERFORMANCE OF THIS SOFTWARE.
***************************************************************************** */
/* global Reflect, Promise, SuppressedError, Symbol, Iterator */


function __decorate(decorators, target, key, desc) {
    var c = arguments.length, r = c < 3 ? target : desc === null ? desc = Object.getOwnPropertyDescriptor(target, key) : desc, d;
    if (typeof Reflect === "object" && typeof Reflect.decorate === "function") r = Reflect.decorate(decorators, target, key, desc);
    else for (var i = decorators.length - 1; i >= 0; i--) if (d = decorators[i]) r = (c < 3 ? d(r) : c > 3 ? d(target, key, r) : d(target, key)) || r;
    return c > 3 && r && Object.defineProperty(target, key, r), r;
}

typeof SuppressedError === "function" ? SuppressedError : function (error, suppressed, message) {
    var e = new Error(message);
    return e.name = "SuppressedError", e.error = error, e.suppressed = suppressed, e;
};

/**
 * @license
 * Copyright 2019 Google LLC
 * SPDX-License-Identifier: BSD-3-Clause
 */
const t$2=globalThis,e$2=t$2.ShadowRoot&&(void 0===t$2.ShadyCSS||t$2.ShadyCSS.nativeShadow)&&"adoptedStyleSheets"in Document.prototype&&"replace"in CSSStyleSheet.prototype,s$2=Symbol(),o$4=new WeakMap;let n$3 = class n{constructor(t,e,o){if(this._$cssResult$=true,o!==s$2)throw Error("CSSResult is not constructable. Use `unsafeCSS` or `css` instead.");this.cssText=t,this.t=e;}get styleSheet(){let t=this.o;const s=this.t;if(e$2&&void 0===t){const e=void 0!==s&&1===s.length;e&&(t=o$4.get(s)),void 0===t&&((this.o=t=new CSSStyleSheet).replaceSync(this.cssText),e&&o$4.set(s,t));}return t}toString(){return this.cssText}};const r$4=t=>new n$3("string"==typeof t?t:t+"",void 0,s$2),i$3=(t,...e)=>{const o=1===t.length?t[0]:e.reduce((e,s,o)=>e+(t=>{if(true===t._$cssResult$)return t.cssText;if("number"==typeof t)return t;throw Error("Value passed to 'css' function must be a 'css' function result: "+t+". Use 'unsafeCSS' to pass non-literal values, but take care to ensure page security.")})(s)+t[o+1],t[0]);return new n$3(o,t,s$2)},S$1=(s,o)=>{if(e$2)s.adoptedStyleSheets=o.map(t=>t instanceof CSSStyleSheet?t:t.styleSheet);else for(const e of o){const o=document.createElement("style"),n=t$2.litNonce;void 0!==n&&o.setAttribute("nonce",n),o.textContent=e.cssText,s.appendChild(o);}},c$2=e$2?t=>t:t=>t instanceof CSSStyleSheet?(t=>{let e="";for(const s of t.cssRules)e+=s.cssText;return r$4(e)})(t):t;

/**
 * @license
 * Copyright 2017 Google LLC
 * SPDX-License-Identifier: BSD-3-Clause
 */const{is:i$2,defineProperty:e$1,getOwnPropertyDescriptor:h$1,getOwnPropertyNames:r$3,getOwnPropertySymbols:o$3,getPrototypeOf:n$2}=Object,a$1=globalThis,c$1=a$1.trustedTypes,l$1=c$1?c$1.emptyScript:"",p$1=a$1.reactiveElementPolyfillSupport,d$1=(t,s)=>t,u$1={toAttribute(t,s){switch(s){case Boolean:t=t?l$1:null;break;case Object:case Array:t=null==t?t:JSON.stringify(t);}return t},fromAttribute(t,s){let i=t;switch(s){case Boolean:i=null!==t;break;case Number:i=null===t?null:Number(t);break;case Object:case Array:try{i=JSON.parse(t);}catch(t){i=null;}}return i}},f$1=(t,s)=>!i$2(t,s),b$1={attribute:true,type:String,converter:u$1,reflect:false,useDefault:false,hasChanged:f$1};Symbol.metadata??=Symbol("metadata"),a$1.litPropertyMetadata??=new WeakMap;let y$1 = class y extends HTMLElement{static addInitializer(t){this._$Ei(),(this.l??=[]).push(t);}static get observedAttributes(){return this.finalize(),this._$Eh&&[...this._$Eh.keys()]}static createProperty(t,s=b$1){if(s.state&&(s.attribute=false),this._$Ei(),this.prototype.hasOwnProperty(t)&&((s=Object.create(s)).wrapped=true),this.elementProperties.set(t,s),!s.noAccessor){const i=Symbol(),h=this.getPropertyDescriptor(t,i,s);void 0!==h&&e$1(this.prototype,t,h);}}static getPropertyDescriptor(t,s,i){const{get:e,set:r}=h$1(this.prototype,t)??{get(){return this[s]},set(t){this[s]=t;}};return {get:e,set(s){const h=e?.call(this);r?.call(this,s),this.requestUpdate(t,h,i);},configurable:true,enumerable:true}}static getPropertyOptions(t){return this.elementProperties.get(t)??b$1}static _$Ei(){if(this.hasOwnProperty(d$1("elementProperties")))return;const t=n$2(this);t.finalize(),void 0!==t.l&&(this.l=[...t.l]),this.elementProperties=new Map(t.elementProperties);}static finalize(){if(this.hasOwnProperty(d$1("finalized")))return;if(this.finalized=true,this._$Ei(),this.hasOwnProperty(d$1("properties"))){const t=this.properties,s=[...r$3(t),...o$3(t)];for(const i of s)this.createProperty(i,t[i]);}const t=this[Symbol.metadata];if(null!==t){const s=litPropertyMetadata.get(t);if(void 0!==s)for(const[t,i]of s)this.elementProperties.set(t,i);}this._$Eh=new Map;for(const[t,s]of this.elementProperties){const i=this._$Eu(t,s);void 0!==i&&this._$Eh.set(i,t);}this.elementStyles=this.finalizeStyles(this.styles);}static finalizeStyles(s){const i=[];if(Array.isArray(s)){const e=new Set(s.flat(1/0).reverse());for(const s of e)i.unshift(c$2(s));}else void 0!==s&&i.push(c$2(s));return i}static _$Eu(t,s){const i=s.attribute;return  false===i?void 0:"string"==typeof i?i:"string"==typeof t?t.toLowerCase():void 0}constructor(){super(),this._$Ep=void 0,this.isUpdatePending=false,this.hasUpdated=false,this._$Em=null,this._$Ev();}_$Ev(){this._$ES=new Promise(t=>this.enableUpdating=t),this._$AL=new Map,this._$E_(),this.requestUpdate(),this.constructor.l?.forEach(t=>t(this));}addController(t){(this._$EO??=new Set).add(t),void 0!==this.renderRoot&&this.isConnected&&t.hostConnected?.();}removeController(t){this._$EO?.delete(t);}_$E_(){const t=new Map,s=this.constructor.elementProperties;for(const i of s.keys())this.hasOwnProperty(i)&&(t.set(i,this[i]),delete this[i]);t.size>0&&(this._$Ep=t);}createRenderRoot(){const t=this.shadowRoot??this.attachShadow(this.constructor.shadowRootOptions);return S$1(t,this.constructor.elementStyles),t}connectedCallback(){this.renderRoot??=this.createRenderRoot(),this.enableUpdating(true),this._$EO?.forEach(t=>t.hostConnected?.());}enableUpdating(t){}disconnectedCallback(){this._$EO?.forEach(t=>t.hostDisconnected?.());}attributeChangedCallback(t,s,i){this._$AK(t,i);}_$ET(t,s){const i=this.constructor.elementProperties.get(t),e=this.constructor._$Eu(t,i);if(void 0!==e&&true===i.reflect){const h=(void 0!==i.converter?.toAttribute?i.converter:u$1).toAttribute(s,i.type);this._$Em=t,null==h?this.removeAttribute(e):this.setAttribute(e,h),this._$Em=null;}}_$AK(t,s){const i=this.constructor,e=i._$Eh.get(t);if(void 0!==e&&this._$Em!==e){const t=i.getPropertyOptions(e),h="function"==typeof t.converter?{fromAttribute:t.converter}:void 0!==t.converter?.fromAttribute?t.converter:u$1;this._$Em=e;const r=h.fromAttribute(s,t.type);this[e]=r??this._$Ej?.get(e)??r,this._$Em=null;}}requestUpdate(t,s,i,e=false,h){if(void 0!==t){const r=this.constructor;if(false===e&&(h=this[t]),i??=r.getPropertyOptions(t),!((i.hasChanged??f$1)(h,s)||i.useDefault&&i.reflect&&h===this._$Ej?.get(t)&&!this.hasAttribute(r._$Eu(t,i))))return;this.C(t,s,i);} false===this.isUpdatePending&&(this._$ES=this._$EP());}C(t,s,{useDefault:i,reflect:e,wrapped:h},r){i&&!(this._$Ej??=new Map).has(t)&&(this._$Ej.set(t,r??s??this[t]),true!==h||void 0!==r)||(this._$AL.has(t)||(this.hasUpdated||i||(s=void 0),this._$AL.set(t,s)),true===e&&this._$Em!==t&&(this._$Eq??=new Set).add(t));}async _$EP(){this.isUpdatePending=true;try{await this._$ES;}catch(t){Promise.reject(t);}const t=this.scheduleUpdate();return null!=t&&await t,!this.isUpdatePending}scheduleUpdate(){return this.performUpdate()}performUpdate(){if(!this.isUpdatePending)return;if(!this.hasUpdated){if(this.renderRoot??=this.createRenderRoot(),this._$Ep){for(const[t,s]of this._$Ep)this[t]=s;this._$Ep=void 0;}const t=this.constructor.elementProperties;if(t.size>0)for(const[s,i]of t){const{wrapped:t}=i,e=this[s];true!==t||this._$AL.has(s)||void 0===e||this.C(s,void 0,i,e);}}let t=false;const s=this._$AL;try{t=this.shouldUpdate(s),t?(this.willUpdate(s),this._$EO?.forEach(t=>t.hostUpdate?.()),this.update(s)):this._$EM();}catch(s){throw t=false,this._$EM(),s}t&&this._$AE(s);}willUpdate(t){}_$AE(t){this._$EO?.forEach(t=>t.hostUpdated?.()),this.hasUpdated||(this.hasUpdated=true,this.firstUpdated(t)),this.updated(t);}_$EM(){this._$AL=new Map,this.isUpdatePending=false;}get updateComplete(){return this.getUpdateComplete()}getUpdateComplete(){return this._$ES}shouldUpdate(t){return  true}update(t){this._$Eq&&=this._$Eq.forEach(t=>this._$ET(t,this[t])),this._$EM();}updated(t){}firstUpdated(t){}};y$1.elementStyles=[],y$1.shadowRootOptions={mode:"open"},y$1[d$1("elementProperties")]=new Map,y$1[d$1("finalized")]=new Map,p$1?.({ReactiveElement:y$1}),(a$1.reactiveElementVersions??=[]).push("2.1.2");

/**
 * @license
 * Copyright 2017 Google LLC
 * SPDX-License-Identifier: BSD-3-Clause
 */
const t$1=globalThis,i$1=t=>t,s$1=t$1.trustedTypes,e=s$1?s$1.createPolicy("lit-html",{createHTML:t=>t}):void 0,h="$lit$",o$2=`lit$${Math.random().toFixed(9).slice(2)}$`,n$1="?"+o$2,r$2=`<${n$1}>`,l=document,c=()=>l.createComment(""),a=t=>null===t||"object"!=typeof t&&"function"!=typeof t,u=Array.isArray,d=t=>u(t)||"function"==typeof t?.[Symbol.iterator],f="[ \t\n\f\r]",v=/<(?:(!--|\/[^a-zA-Z])|(\/?[a-zA-Z][^>\s]*)|(\/?$))/g,_=/-->/g,m=/>/g,p=RegExp(`>|${f}(?:([^\\s"'>=/]+)(${f}*=${f}*(?:[^ \t\n\f\r"'\`<>=]|("|')|))|$)`,"g"),g=/'/g,$=/"/g,y=/^(?:script|style|textarea|title)$/i,x=t=>(i,...s)=>({_$litType$:t,strings:i,values:s}),b=x(1),E=Symbol.for("lit-noChange"),A=Symbol.for("lit-nothing"),C=new WeakMap,P=l.createTreeWalker(l,129);function V(t,i){if(!u(t)||!t.hasOwnProperty("raw"))throw Error("invalid template strings array");return void 0!==e?e.createHTML(i):i}const N=(t,i)=>{const s=t.length-1,e=[];let n,l=2===i?"<svg>":3===i?"<math>":"",c=v;for(let i=0;i<s;i++){const s=t[i];let a,u,d=-1,f=0;for(;f<s.length&&(c.lastIndex=f,u=c.exec(s),null!==u);)f=c.lastIndex,c===v?"!--"===u[1]?c=_:void 0!==u[1]?c=m:void 0!==u[2]?(y.test(u[2])&&(n=RegExp("</"+u[2],"g")),c=p):void 0!==u[3]&&(c=p):c===p?">"===u[0]?(c=n??v,d=-1):void 0===u[1]?d=-2:(d=c.lastIndex-u[2].length,a=u[1],c=void 0===u[3]?p:'"'===u[3]?$:g):c===$||c===g?c=p:c===_||c===m?c=v:(c=p,n=void 0);const x=c===p&&t[i+1].startsWith("/>")?" ":"";l+=c===v?s+r$2:d>=0?(e.push(a),s.slice(0,d)+h+s.slice(d)+o$2+x):s+o$2+(-2===d?i:x);}return [V(t,l+(t[s]||"<?>")+(2===i?"</svg>":3===i?"</math>":"")),e]};class S{constructor({strings:t,_$litType$:i},e){let r;this.parts=[];let l=0,a=0;const u=t.length-1,d=this.parts,[f,v]=N(t,i);if(this.el=S.createElement(f,e),P.currentNode=this.el.content,2===i||3===i){const t=this.el.content.firstChild;t.replaceWith(...t.childNodes);}for(;null!==(r=P.nextNode())&&d.length<u;){if(1===r.nodeType){if(r.hasAttributes())for(const t of r.getAttributeNames())if(t.endsWith(h)){const i=v[a++],s=r.getAttribute(t).split(o$2),e=/([.?@])?(.*)/.exec(i);d.push({type:1,index:l,name:e[2],strings:s,ctor:"."===e[1]?I:"?"===e[1]?L:"@"===e[1]?z:H}),r.removeAttribute(t);}else t.startsWith(o$2)&&(d.push({type:6,index:l}),r.removeAttribute(t));if(y.test(r.tagName)){const t=r.textContent.split(o$2),i=t.length-1;if(i>0){r.textContent=s$1?s$1.emptyScript:"";for(let s=0;s<i;s++)r.append(t[s],c()),P.nextNode(),d.push({type:2,index:++l});r.append(t[i],c());}}}else if(8===r.nodeType)if(r.data===n$1)d.push({type:2,index:l});else {let t=-1;for(;-1!==(t=r.data.indexOf(o$2,t+1));)d.push({type:7,index:l}),t+=o$2.length-1;}l++;}}static createElement(t,i){const s=l.createElement("template");return s.innerHTML=t,s}}function M(t,i,s=t,e){if(i===E)return i;let h=void 0!==e?s._$Co?.[e]:s._$Cl;const o=a(i)?void 0:i._$litDirective$;return h?.constructor!==o&&(h?._$AO?.(false),void 0===o?h=void 0:(h=new o(t),h._$AT(t,s,e)),void 0!==e?(s._$Co??=[])[e]=h:s._$Cl=h),void 0!==h&&(i=M(t,h._$AS(t,i.values),h,e)),i}class R{constructor(t,i){this._$AV=[],this._$AN=void 0,this._$AD=t,this._$AM=i;}get parentNode(){return this._$AM.parentNode}get _$AU(){return this._$AM._$AU}u(t){const{el:{content:i},parts:s}=this._$AD,e=(t?.creationScope??l).importNode(i,true);P.currentNode=e;let h=P.nextNode(),o=0,n=0,r=s[0];for(;void 0!==r;){if(o===r.index){let i;2===r.type?i=new k(h,h.nextSibling,this,t):1===r.type?i=new r.ctor(h,r.name,r.strings,this,t):6===r.type&&(i=new Z(h,this,t)),this._$AV.push(i),r=s[++n];}o!==r?.index&&(h=P.nextNode(),o++);}return P.currentNode=l,e}p(t){let i=0;for(const s of this._$AV) void 0!==s&&(void 0!==s.strings?(s._$AI(t,s,i),i+=s.strings.length-2):s._$AI(t[i])),i++;}}class k{get _$AU(){return this._$AM?._$AU??this._$Cv}constructor(t,i,s,e){this.type=2,this._$AH=A,this._$AN=void 0,this._$AA=t,this._$AB=i,this._$AM=s,this.options=e,this._$Cv=e?.isConnected??true;}get parentNode(){let t=this._$AA.parentNode;const i=this._$AM;return void 0!==i&&11===t?.nodeType&&(t=i.parentNode),t}get startNode(){return this._$AA}get endNode(){return this._$AB}_$AI(t,i=this){t=M(this,t,i),a(t)?t===A||null==t||""===t?(this._$AH!==A&&this._$AR(),this._$AH=A):t!==this._$AH&&t!==E&&this._(t):void 0!==t._$litType$?this.$(t):void 0!==t.nodeType?this.T(t):d(t)?this.k(t):this._(t);}O(t){return this._$AA.parentNode.insertBefore(t,this._$AB)}T(t){this._$AH!==t&&(this._$AR(),this._$AH=this.O(t));}_(t){this._$AH!==A&&a(this._$AH)?this._$AA.nextSibling.data=t:this.T(l.createTextNode(t)),this._$AH=t;}$(t){const{values:i,_$litType$:s}=t,e="number"==typeof s?this._$AC(t):(void 0===s.el&&(s.el=S.createElement(V(s.h,s.h[0]),this.options)),s);if(this._$AH?._$AD===e)this._$AH.p(i);else {const t=new R(e,this),s=t.u(this.options);t.p(i),this.T(s),this._$AH=t;}}_$AC(t){let i=C.get(t.strings);return void 0===i&&C.set(t.strings,i=new S(t)),i}k(t){u(this._$AH)||(this._$AH=[],this._$AR());const i=this._$AH;let s,e=0;for(const h of t)e===i.length?i.push(s=new k(this.O(c()),this.O(c()),this,this.options)):s=i[e],s._$AI(h),e++;e<i.length&&(this._$AR(s&&s._$AB.nextSibling,e),i.length=e);}_$AR(t=this._$AA.nextSibling,s){for(this._$AP?.(false,true,s);t!==this._$AB;){const s=i$1(t).nextSibling;i$1(t).remove(),t=s;}}setConnected(t){ void 0===this._$AM&&(this._$Cv=t,this._$AP?.(t));}}class H{get tagName(){return this.element.tagName}get _$AU(){return this._$AM._$AU}constructor(t,i,s,e,h){this.type=1,this._$AH=A,this._$AN=void 0,this.element=t,this.name=i,this._$AM=e,this.options=h,s.length>2||""!==s[0]||""!==s[1]?(this._$AH=Array(s.length-1).fill(new String),this.strings=s):this._$AH=A;}_$AI(t,i=this,s,e){const h=this.strings;let o=false;if(void 0===h)t=M(this,t,i,0),o=!a(t)||t!==this._$AH&&t!==E,o&&(this._$AH=t);else {const e=t;let n,r;for(t=h[0],n=0;n<h.length-1;n++)r=M(this,e[s+n],i,n),r===E&&(r=this._$AH[n]),o||=!a(r)||r!==this._$AH[n],r===A?t=A:t!==A&&(t+=(r??"")+h[n+1]),this._$AH[n]=r;}o&&!e&&this.j(t);}j(t){t===A?this.element.removeAttribute(this.name):this.element.setAttribute(this.name,t??"");}}class I extends H{constructor(){super(...arguments),this.type=3;}j(t){this.element[this.name]=t===A?void 0:t;}}class L extends H{constructor(){super(...arguments),this.type=4;}j(t){this.element.toggleAttribute(this.name,!!t&&t!==A);}}class z extends H{constructor(t,i,s,e,h){super(t,i,s,e,h),this.type=5;}_$AI(t,i=this){if((t=M(this,t,i,0)??A)===E)return;const s=this._$AH,e=t===A&&s!==A||t.capture!==s.capture||t.once!==s.once||t.passive!==s.passive,h=t!==A&&(s===A||e);e&&this.element.removeEventListener(this.name,this,s),h&&this.element.addEventListener(this.name,this,t),this._$AH=t;}handleEvent(t){"function"==typeof this._$AH?this._$AH.call(this.options?.host??this.element,t):this._$AH.handleEvent(t);}}class Z{constructor(t,i,s){this.element=t,this.type=6,this._$AN=void 0,this._$AM=i,this.options=s;}get _$AU(){return this._$AM._$AU}_$AI(t){M(this,t);}}const B=t$1.litHtmlPolyfillSupport;B?.(S,k),(t$1.litHtmlVersions??=[]).push("3.3.2");const D=(t,i,s)=>{const e=s?.renderBefore??i;let h=e._$litPart$;if(void 0===h){const t=s?.renderBefore??null;e._$litPart$=h=new k(i.insertBefore(c(),t),t,void 0,s??{});}return h._$AI(t),h};

/**
 * @license
 * Copyright 2017 Google LLC
 * SPDX-License-Identifier: BSD-3-Clause
 */const s=globalThis;class i extends y$1{constructor(){super(...arguments),this.renderOptions={host:this},this._$Do=void 0;}createRenderRoot(){const t=super.createRenderRoot();return this.renderOptions.renderBefore??=t.firstChild,t}update(t){const r=this.render();this.hasUpdated||(this.renderOptions.isConnected=this.isConnected),super.update(t),this._$Do=D(r,this.renderRoot,this.renderOptions);}connectedCallback(){super.connectedCallback(),this._$Do?.setConnected(true);}disconnectedCallback(){super.disconnectedCallback(),this._$Do?.setConnected(false);}render(){return E}}i._$litElement$=true,i["finalized"]=true,s.litElementHydrateSupport?.({LitElement:i});const o$1=s.litElementPolyfillSupport;o$1?.({LitElement:i});(s.litElementVersions??=[]).push("4.2.2");

/**
 * @license
 * Copyright 2017 Google LLC
 * SPDX-License-Identifier: BSD-3-Clause
 */
const t=t=>(e,o)=>{ void 0!==o?o.addInitializer(()=>{customElements.define(t,e);}):customElements.define(t,e);};

/**
 * @license
 * Copyright 2017 Google LLC
 * SPDX-License-Identifier: BSD-3-Clause
 */const o={attribute:true,type:String,converter:u$1,reflect:false,hasChanged:f$1},r$1=(t=o,e,r)=>{const{kind:n,metadata:i}=r;let s=globalThis.litPropertyMetadata.get(i);if(void 0===s&&globalThis.litPropertyMetadata.set(i,s=new Map),"setter"===n&&((t=Object.create(t)).wrapped=true),s.set(r.name,t),"accessor"===n){const{name:o}=r;return {set(r){const n=e.get.call(this);e.set.call(this,r),this.requestUpdate(o,n,t,true,r);},init(e){return void 0!==e&&this.C(o,void 0,t,e),e}}}if("setter"===n){const{name:o}=r;return function(r){const n=this[o];e.call(this,r),this.requestUpdate(o,n,t,true,r);}}throw Error("Unsupported decorator location: "+n)};function n(t){return (e,o)=>"object"==typeof o?r$1(t,e,o):((t,e,o)=>{const r=e.hasOwnProperty(o);return e.constructor.createProperty(o,t),r?Object.getOwnPropertyDescriptor(e,o):void 0})(t,e,o)}

/**
 * @license
 * Copyright 2017 Google LLC
 * SPDX-License-Identifier: BSD-3-Clause
 */function r(r){return n({...r,state:true,attribute:false})}

/**
 * Lovelace card scope for one thermostat or a list of thermostats.
 * A filtered card is a UI scope, not a security boundary: the backend
 * still applies schedules for every assigned entity.
 *
 * `entity` (string or list) and `entities` (list or comma/JSON string)
 * are unioned and de-duplicated. Order is `entity` first, then `entities`.
 * Empty values are ignored. No ids means no filter (house-wide editor).
 */
function normalizeEntityFilter(source) {
    const ordered = [];
    const seen = new Set();
    const add = (value) => {
        if (typeof value !== 'string') {
            return;
        }
        const id = value.trim();
        if (!id || seen.has(id)) {
            return;
        }
        seen.add(id);
        ordered.push(id);
    };
    const walk = (value) => {
        if (value == null) {
            return;
        }
        if (typeof value === 'string') {
            const trimmed = value.trim();
            if (!trimmed) {
                return;
            }
            if (trimmed.startsWith('[')) {
                try {
                    walk(JSON.parse(trimmed));
                    return;
                }
                catch {
                    // Fall through to a comma-separated list.
                }
            }
            trimmed.split(',').forEach(add);
            return;
        }
        if (Array.isArray(value)) {
            value.forEach(walk);
            return;
        }
        if (typeof value === 'object') {
            const record = value;
            if ('entity' in record) {
                walk(record.entity);
            }
            if ('entities' in record) {
                walk(record.entities);
            }
        }
    };
    walk(source);
    return ordered.length ? ordered : null;
}

const FEATURE_TYPE = 'custom:climate-scheduler-controls';
const HVAC_FEATURE = { type: 'climate-hvac-modes', hvac_modes: ['auto', 'off'] };
function isSupported(hass, context) {
    const entityId = context.entity_id;
    const attributes = entityId ? hass.states[entityId]?.attributes : undefined;
    return Boolean(entityId?.startsWith('climate.') &&
        attributes?.group_name &&
        Array.isArray(attributes.member_entities));
}
let ClimateSchedulerControls = class ClimateSchedulerControls extends i {
    constructor() {
        super(...arguments);
        this._busy = false;
        this._error = '';
    }
    static getStubConfig() {
        return { type: FEATURE_TYPE };
    }
    setConfig(config) {
        if (config?.type !== FEATURE_TYPE) {
            throw new Error('Invalid Climate Scheduler controls configuration');
        }
    }
    render() {
        const hass = this.hass;
        const context = this.context;
        if (!hass || !context || !isSupported(hass, context)) {
            return A;
        }
        const stateObj = context.entity_id ? hass.states[context.entity_id] : undefined;
        const disabled = this._busy || stateObj?.state !== 'auto' ||
            stateObj.attributes.schedule_enabled !== true ||
            !stateObj.attributes.member_entities?.length;
        return b `
      <div class="controls">
        <hui-card-feature
          .hass=${hass}
          .context=${context}
          .feature=${HVAC_FEATURE}
        ></hui-card-feature>
        <button
          type="button"
          title="Advance schedule"
          aria-label="Advance schedule"
          aria-busy=${this._busy}
          ?disabled=${disabled}
          @click=${this._advance}
        >
          <ha-icon icon="mdi:clock-fast" aria-hidden="true"></ha-icon>
        </button>
      </div>
      ${this._error ? b `<p class="error" role="alert">${this._error}</p>` : A}
    `;
    }
    async _advance(event) {
        event.stopPropagation();
        if (this._busy)
            return;
        this._busy = true;
        this._error = '';
        try {
            const hass = this.hass;
            const entityId = this.context?.entity_id;
            const groupName = entityId ? hass?.states[entityId]?.attributes.group_name : undefined;
            if (!hass || !groupName) {
                throw new Error('Climate Scheduler group is unavailable');
            }
            await hass.callService('climate_scheduler', 'advance_group', {
                schedule_id: groupName,
            });
        }
        catch (error) {
            console.error('[Climate Scheduler] Failed to advance schedule:', error);
            this._error = `Unable to advance schedule: ${error instanceof Error ? error.message : String(error)}`;
        }
        finally {
            this._busy = false;
        }
    }
};
ClimateSchedulerControls.styles = i$3 `
    :host {
      display: block;
    }
    .controls {
      display: flex;
      align-items: center;
      gap: var(--feature-button-spacing, 12px);
    }
    hui-card-feature {
      flex: 1;
      min-width: 0;
    }
    button {
      flex: 0 0 var(--feature-height, 42px);
      height: var(--feature-height, 42px);
      display: inline-flex;
      align-items: center;
      justify-content: center;
      border: none;
      border-radius: var(--feature-border-radius, 12px);
      background: var(--secondary-background-color, #eee);
      color: var(--primary-text-color, #212121);
      cursor: pointer;
    }
    button:disabled {
      opacity: 0.4;
      cursor: default;
    }
    button:focus-visible {
      outline: 2px solid var(--primary-color, #03a9f4);
      outline-offset: 2px;
    }
    .error {
      margin: 8px 0 0;
      color: var(--error-color, #db4437);
    }
  `;
__decorate([
    n({ attribute: false })
], ClimateSchedulerControls.prototype, "hass", void 0);
__decorate([
    n({ attribute: false })
], ClimateSchedulerControls.prototype, "context", void 0);
__decorate([
    r()
], ClimateSchedulerControls.prototype, "_busy", void 0);
__decorate([
    r()
], ClimateSchedulerControls.prototype, "_error", void 0);
ClimateSchedulerControls = __decorate([
    t('climate-scheduler-controls')
], ClimateSchedulerControls);
window.customCardFeatures = window.customCardFeatures || [];
window.customCardFeatures.push({
    type: 'climate-scheduler-controls',
    name: 'Climate Scheduler controls',
    isSupported,
});

/**
 * Climate Scheduler Card
 */
// Version checking - detect if browser cache is stale
(async function () {
    try {
        const scriptUrl = document.currentScript?.src || new URL(import.meta.url).href;
        const loadedVersion = new URL(scriptUrl).searchParams.get('v');
        // Fetch the current server version
        const response = await fetch('/climate_scheduler/static/.version');
        if (response.ok) {
            const serverVersion = (await response.text()).trim().split(',')[0];
            // Compare versions - if they don't match, user has stale cache
            if (loadedVersion && serverVersion && loadedVersion !== serverVersion) {
                console.warn('[Climate Scheduler] Version mismatch detected. Loaded:', loadedVersion, 'Server:', serverVersion);
                // Store in sessionStorage to avoid showing repeatedly
                const notificationKey = 'climate_scheduler_refresh_shown';
                const shownVersion = sessionStorage.getItem(notificationKey);
                if (shownVersion !== serverVersion) {
                    // Show persistent notification
                    const event = new Event('hass-notification', {
                        bubbles: true,
                        cancelable: false,
                        composed: true
                    });
                    event.detail = {
                        message: 'Climate Scheduler has been updated. Please refresh your browser (Ctrl+F5 or Cmd+Shift+R) to load the new version.',
                        duration: 0 // Persistent notification
                    };
                    document.body.dispatchEvent(event);
                    // Mark as shown for this session
                    sessionStorage.setItem(notificationKey, serverVersion);
                    console.info('[Climate Scheduler] Refresh notification displayed');
                }
            }
        }
    }
    catch (e) {
        console.warn('[Climate Scheduler] Version check failed:', e);
    }
})();
let ClimateSchedulerCard = class ClimateSchedulerCard extends i {
    constructor() {
        super(...arguments);
        this._config = {};
        this._hasIntegration = false;
        this._errorMessage = null;
        this._panelLoaded = false;
    }
    static getConfigElement() { return null; }
    static getStubConfig() { return {}; }
    setConfig(config) {
        this._config = config || {};
    }
    async firstUpdated() {
        await this._loadPanel();
    }
    updated(changedProperties) {
        if (changedProperties.has('hass') && this.hass && !this._panelLoaded) {
            this._loadPanel();
        }
    }
    render() {
        if (this._errorMessage) {
            return b `
        <div class="wrapper">
          <div class="message error">
            ${this._errorMessage}
          </div>
        </div>
      `;
        }
        if (!this.hass) {
            return b `
        <div class="wrapper">
          <div class="message warning">Waiting for Home Assistant connection...</div>
        </div>
      `;
        }
        if (!this._hasIntegration) {
            return b `
        <div class="wrapper">
          <div class="message error">
            <h3>❌ Climate Scheduler Integration Not Found</h3>
            <p>This card requires the Climate Scheduler integration to be installed.</p>
            <p>Install it from HACS or visit: 
              <a href="https://github.com/kneave/climate-scheduler" target="_blank">
                github.com/kneave/climate-scheduler
              </a>
            </p>
          </div>
        </div>
      `;
        }
        const entityFilter = normalizeEntityFilter(this._config);
        return b `
      <div class="wrapper">
        <climate-scheduler-panel 
          .hass=${this.hass}
          .entityFilter=${entityFilter}
          embed="1">
        </climate-scheduler-panel>
      </div>
    `;
    }
    async _loadPanel() {
        // Check if integration is installed
        if (!this.hass) {
            return;
        }
        // Check if climate_scheduler domain services exist
        this._hasIntegration = this.hass.services?.climate_scheduler !== undefined;
        if (!this._hasIntegration) {
            this.requestUpdate();
            return;
        }
        // Load panel module
        try {
            // Determine base path - try integration-hosted static path first, fallback to standalone
            const scriptUrl = import.meta.url;
            // Integration registers frontend at /<domain>/static
            const basePath = '/climate_scheduler/static';
            // Only accept the integration-hosted static path; do not fallback.
            const testResponse = await fetch(`${basePath}/.version`);
            if (!testResponse.ok) {
                throw new Error('Integration frontend not found at /climate_scheduler/static');
            }
            const hacstag = new URL(scriptUrl).searchParams.get('hacstag');
            const versionParam = new URL(scriptUrl).searchParams.get('v');
            let versionString = null;
            // Check .version file first - if it has a timestamp, prioritize it over hacstag
            try {
                const response = await fetch(`${basePath}/.version`);
                if (response.ok) {
                    const versionText = (await response.text()).trim();
                    if (versionText.includes(',')) {
                        // Has timestamp - this is a dev deployment, use it instead of hacstag
                        versionString = versionText;
                    }
                    else if (!hacstag && !versionParam) {
                        // No timestamp and no hacstag - production release via script
                        versionString = versionText;
                    }
                }
            }
            catch (e) {
                console.warn('Failed to load .version file:', e);
            }
            // Prefer v= param (bundled integration), then hacstag (HACS standalone)
            if (!versionString && versionParam) {
                versionString = versionParam;
            }
            else if (!versionString && hacstag) {
                versionString = hacstag;
            }
            if (!customElements.get('climate-scheduler-panel')) {
                await import(`${basePath}/panel.js?v=${versionString}`);
            }
            this._panelLoaded = true;
            this.requestUpdate();
        }
        catch (e) {
            this._errorMessage = b `
        Failed to load panel module: ${e.message}<br>
        Make sure the Climate Scheduler integration is installed and the frontend is available at /climate_scheduler/static
      `;
            this.requestUpdate();
        }
    }
    getCardSize() {
        return 10;
    }
};
ClimateSchedulerCard.styles = i$3 `
    :host {
      display: block;
    }
    .wrapper {
      width: 100%;
      min-height: 400px;
    }
    .message {
      padding: 16px;
    }
    .error {
      color: var(--error-color, red);
      border: 1px solid var(--error-color, red);
      border-radius: 4px;
      margin: 16px;
    }
    .warning {
      color: var(--warning-color, orange);
    }
    .error a {
      color: var(--primary-color, #03a9f4);
    }
  `;
__decorate([
    n({ type: Object })
], ClimateSchedulerCard.prototype, "hass", void 0);
__decorate([
    r()
], ClimateSchedulerCard.prototype, "_config", void 0);
__decorate([
    r()
], ClimateSchedulerCard.prototype, "_hasIntegration", void 0);
__decorate([
    r()
], ClimateSchedulerCard.prototype, "_errorMessage", void 0);
__decorate([
    r()
], ClimateSchedulerCard.prototype, "_panelLoaded", void 0);
ClimateSchedulerCard = __decorate([
    t('climate-scheduler-card')
], ClimateSchedulerCard);
// Register card in the Lovelace picker as the module loads: element
// constructors only run once an instance exists, which is too late for the
// Add Card dialog.
try {
    window.customCards = window.customCards || [];
    const cardType = 'climate-scheduler-card';
    if (!window.customCards.some((c) => c.type === cardType)) {
        window.customCards.push({
            type: cardType,
            name: 'Climate Scheduler Card',
            description: 'Full Climate Scheduler UI as a Lovelace card',
            preview: false,
        });
        console.info('[Climate Scheduler] Card registered in picker');
    }
}
catch (e) {
    console.error('[Climate Scheduler] Failed to register card in picker:', e);
}

export { ClimateSchedulerCard };
//# sourceMappingURL=climate-scheduler-card.js.map
