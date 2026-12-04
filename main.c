#include <stdio.h>
#include <stdlib.h>

struct square{
    int ID;
    int width;
    int height;
};

int compare(const void* a,const void* b){
    const struct square* a1=a;
    const struct square* b1=b;
    return (b1->height)-(a1->height);
}



struct bin{
    int height;
    int width_left;
    struct bin* next_bin;
};


struct bin* find(struct square squares,struct bin* bin_start)
{
    int width=squares.width;
    int height=squares.height;
    while(bin_start->height<height||bin_start->width_left<width)
    {
        bin_start=bin_start->next_bin;
        if(bin_start==NULL)
        return NULL;
    }
    return bin_start;
}   

int main()
{
    int number_square,total_width;
    scanf("%d %d",&number_square,&total_width);
    struct square* squares=malloc(sizeof(struct square)*number_square);
    //int *top_height=malloc(sizeof(int)*number_square);
    for(int i=0;i<number_square;i++)
    {
        int ID,width,height;
        scanf("%d %d %d",&ID,&width,&height);
        squares[i].height=height;
        squares[i].ID=ID;
        squares[i].width=width;
    }
    qsort(squares,number_square,sizeof(struct square),compare);

    struct bin * bin_start=malloc(sizeof(struct bin));
    bin_start->height=squares[0].height;
    bin_start->width_left=total_width-squares[0].width;
    bin_start->next_bin=NULL;
    int sum_height=bin_start->height;

    for(int i=1;i<number_square;i++)
    {
        struct bin* target_bin=find(squares[i],bin_start);
        if(target_bin==NULL)
        {
            target_bin=malloc(sizeof(struct bin));
            target_bin->height=squares[i].height;
            target_bin->width_left=total_width-squares[i].width;
            target_bin->next_bin=NULL;
            sum_height+=target_bin->height;
            target_bin->next_bin=bin_start;
            bin_start=target_bin;
        }
        else
        {
            target_bin->width_left-=squares[i].width;
        }
    }
    printf("%d",sum_height);
    free(squares);
}

