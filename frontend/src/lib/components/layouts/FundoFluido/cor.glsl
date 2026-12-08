precision highp float;
uniform sampler2D velocity;
uniform sampler2D palette;
uniform vec4 bgColor;
varying vec2 uv;
void main(){
  vec2 vel=texture2D(velocity,uv).xy;
  float lenv=clamp(length(vel),0.0,1.0);
  vec3 c=texture2D(palette,vec2(lenv,0.5)).rgb;
  vec3 outRGB=mix(bgColor.rgb,c,lenv);
  float outA=mix(bgColor.a,1.0,lenv);
  gl_FragColor=vec4(outRGB,outA);
}
