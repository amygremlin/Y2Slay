#pragma once
#include <array>
#include <string>
#include <algorithm>
#include <cmath>
#include <cctype>
#include <fstream>
using C=uint32_t;using std::string;constexpr int W=320,H=240;
constexpr C ink=0xff46566b,muted=0xff718399,white=0xffffffff,edge=0xffbac8d4,teal=0xff60b9c1;
inline C mix(C a,C b,double t){C c=0xff000000;for(int k=0;k<24;k+=8)c|=C(int(((a>>k)&255)*(1-t)+((b>>k)&255)*t))<<k;return c;}
struct Canvas{std::array<C,W*H> p{};
 void dot(int x,int y,C c){if(x>=0&&x<W&&y>=0&&y<H)p[y*W+x]=c;}
 void rect(int x,int y,int w,int h,C c){for(int j=y;j<y+h;j++)for(int i=x;i<x+w;i++)dot(i,j,c);}
 void round(int x,int y,int w,int h,int r,C a,C b){if(w<=0||h<=0)return;r=std::max(0,std::min({r,w/2,h/2}));for(int j=0;j<h;j++){C c=mix(a,b,double(j)/std::max(1,h-1));for(int i=0;i<w;i++){int dx=std::max({r-i,0,i-(w-1-r)}),dy=std::max({r-j,0,j-(h-1-r)});if(dx*dx+dy*dy<=r*r)dot(x+i,y+j,c);}}}
 void line(int x,int y,int X,int Y,C c,int t=1){int dx=abs(X-x),sx=x<X?1:-1,dy=-abs(Y-y),sy=y<Y?1:-1,e=dx+dy;while(true){rect(x-t/2,y-t/2,t,t,c);if(x==X&&y==Y)break;int e2=2*e;if(e2>=dy){e+=dy;x+=sx;}if(e2<=dx){e+=dx;y+=sy;}}}
 void circle(int x,int y,int r,C a,C b){for(int j=-r;j<=r;j++)for(int i=-r;i<=r;i++)if(i*i+j*j<=r*r)dot(x+i,y+j,mix(a,b,double(j+r)/std::max(1,r*2)));}
 void panel(int x,int y,int w,int h,int r=7){round(x,y+2,w,h,r,0xffbdc9d5,0xffb0bdc9);round(x,y,w,h,r,white,edge);round(x+1,y+1,w-2,h-2,r-1,white,0xffe8eef3);}
 void text(int x,int y,string s,C col=ink,int scale=1,int max=320){static const string alphabet="ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 .:/-+!?&_'()<>";static const char* rows[]={"0E11111F111111","1E11111E11111E","0F10101010100F","1E11111111111E","1F10101E10101F","1F10101E101010","0F10101711110F","1111111F111111","0E04040404040E","0702020212120C","11121418141211","1010101010101F","111B1515111111","11191513111111","0E11111111110E","1E11111E101010","0E11111115120D","1E11111E141211","0F10100E01011E","1F040404040404","1111111111110E","11111111110A04","11111115151B11","11110A040A1111","11110A04040404","1F01020408101F","0E11131519110E","040C040404040E","0E11010204081F","1E01010601011E","02060A121F0202","1F10101E01011E","0E10101E11110E","1F010204080808","0E11110E11110E","0E11110F01010E","00000000000000","00000000000C0C","000C0C000C0C00","01020404081010","0000001F000000","0004041F040400","04040404040004","0E110102040004","0C12140C15120D","0000000000001F","04040000000000","02040808080402","08040202020408","02040810080402","08040201020408"};for(char ch:s){if(x+5*scale>max)break;auto n=alphabet.find(char(std::toupper(static_cast<unsigned char>(ch))));if(n==string::npos)n=alphabet.find('?');auto pat=rows[n];for(int j=0;j<7;j++){auto hex=[](char a){return a<='9'?a-'0':a-'A'+10;};int v=hex(pat[j*2])*16+hex(pat[j*2+1]);for(int i=0;i<5;i++)if(v&(1<<(4-i)))rect(x+i*scale,y+j*scale,scale,scale,col);}x+=6*scale;}}
 void center(int x,int y,const string&s,C c=ink){text(x-int(s.size())*3,y,s,c);}
 void save(const string& path){std::ofstream f(path,std::ios::binary);f<<"P6\n320 240\n255\n";for(C c:p){char b[]={char(c>>16),char(c>>8),char(c)};f.write(b,3);}}
 void art(int x,int y,int size){round(x,y+2,size,size,5,0xffa0a8b9,0xffa0a8b9);round(x,y,size,size,5,0xff453e76,0xffdf9dbf);int r=size/4;circle(x+size/2,y+size/3,r,0xffffe4e7,0xfff3c5db);circle(x+size/2+size/10,y+size/3-size/12,r-2,0xff72628f,0xff9675a3);for(int i=0;i<5;i++){int xx=x+6+(i*19)%(size-12),yy=y+8+(i*13)%(size/2);line(xx-2,yy,xx+2,yy,white);line(xx,yy-2,xx,yy+2,white);}for(int j=0;j<size/3;j++){int w=int(double(j)/std::max(1,size/3)*size);rect(x+(size-w)/2,y+size-size/3+j,w,1,0xff494365);}}
 void icon(int x,int y,int i){C a[]={0xffffd5e8,0xffe3dbfc,0xffc9edff,0xffe5eff4},b[]={0xffd96caa,0xff9984cb,0xff70a9d2,0xff8f9eae};round(x,y,43,43,9,a[i],b[i]);round(x+3,y+3,37,17,6,mix(a[i],white,.45),a[i]);if(i==0){line(x+16,y+13,x+16,y+30,white,3);line(x+16,y+13,x+30,y+10,white,3);line(x+30,y+10,x+30,y+27,white,3);circle(x+12,y+31,5,white,white);circle(x+26,y+28,5,white,white);}else if(i==1){round(x+9,y+9,25,26,4,white,0xffe9e2fb);circle(x+21,y+22,9,0xffb1a0df,0xff7466a1);circle(x+21,y+22,3,white,white);}else if(i==2){round(x+7,y+13,29,19,5,white,0xffe8f4ff);round(x+11,y+17,14,10,2,0xffa3b8ce,0xff6c89a6);circle(x+29,y+21,2,0xff6c89a6,0xff6c89a6);circle(x+32,y+25,2,0xff6c89a6,0xff6c89a6);}else{for(int j=0;j<8;j++){double t=j*3.14159265/4;circle(x+21+int(cos(t)*12),y+21+int(sin(t)*12),4,white,white);}circle(x+21,y+21,12,white,0xffe7eef5);circle(x+21,y+21,6,0xffa3b1c0,0xff8999ac);}}
};
